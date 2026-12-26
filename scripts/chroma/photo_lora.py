"""Chroma Realistic Style, applied as a side branch without requantizing Q6."""

from pathlib import Path

import mlx.core as mx
from mlx import nn

WEIGHTS = Path(__file__).with_name("extras") / "realism.safetensors"


class AdaptedLinear(nn.Module):
    def __init__(self, base, down, up, scale):
        super().__init__()
        self.base, self.down, self.up, self.scale = base, down, up, scale

    def __call__(self, x):
        original = self.base(x)
        delta = (x.astype(self.down.dtype) @ self.down.T) @ self.up.T
        return original + (delta * self.scale).astype(original.dtype)


def attach(model, scale):
    weights = mx.load(str(WEIGHTS))
    pairs = 0
    projections = 0

    def wrap(key, *targets):
        nonlocal pairs, projections
        key = "diffusion_model." + key
        a, b = (weights.pop(key + ".lora_" + axis + ".weight") for axis in "AB")
        if a.shape[0] != 32 or b.shape[1] != a.shape[0]:
            raise ValueError(f"Unexpected LoRA rank in {key}")
        # The original checkpoint combines Q/K/V and (for single blocks) the
        # MLP projection. MLX stores each separately, in this same row order.
        start = 0
        for parent, name in targets:
            layer = parent[name]
            rows, cols = layer.weight.shape
            if isinstance(layer, nn.QuantizedLinear):
                cols = cols * 32 // layer.bits
            if cols != a.shape[1] or start + rows > b.shape[0]:
                raise ValueError(f"Incompatible LoRA shapes in {key}")
            parent[name] = AdaptedLinear(layer, a, b[start : start + rows], scale)
            start += rows
            projections += 1
        if start != b.shape[0]:
            raise ValueError(f"Unmapped LoRA rows in {key}")
        pairs += 1

    for i, block in enumerate(model.transformer_blocks):
        key = f"double_blocks.{i}."
        attn = block.attn
        wrap(key + "img_attn.qkv", *((attn, "to_" + v) for v in "qkv"))
        wrap(key + "txt_attn.qkv", *((attn, "add_" + v + "_proj") for v in "qkv"))
        wrap(key + "img_attn.proj", (attn.to_out, 0))
        wrap(key + "txt_attn.proj", (attn, "to_add_out"))
        for stream, ff in [("img", block.ff), ("txt", block.ff_context)]:
            wrap(key + stream + "_mlp.0", (ff.net[0], "proj"))
            wrap(key + stream + "_mlp.2", (ff.net, 2))
    for i, block in enumerate(model.single_transformer_blocks):
        key = f"single_blocks.{i}."
        wrap(key + "linear1", *((block.attn, "to_" + v) for v in "qkv"), (block, "proj_mlp"))
        wrap(key + "linear2", (block, "proj_out"))
    if weights or pairs != 228 or projections != 418:
        raise ValueError(f"Unexpected LoRA layout ({pairs} pairs, {projections} projections)")
    mx.eval(model.parameters())
    return pairs, projections
