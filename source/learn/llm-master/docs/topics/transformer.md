# Transformer 专题

## 原理路线

1. [为什么大模型绕不开 Transformer](docs/llm/transformer/transformer_base_1.md)
2. [Transformer 数据流](docs/llm/transformer/transformer_data_flow.md)
3. [Q、K、V 与 Attention](docs/llm/transformer/qkv.md)
4. [Attention 计算全过程](docs/llm/transformer/qkv_cal.md)
5. [Multi-Head Attention](docs/llm/transformer/mha.md)
6. [位置编码](docs/llm/transformer/pos_encode.md)
7. [Transformer Block](docs/llm/transformer/transformer_structure.md)
8. [残差、LayerNorm 与 FFN](docs/llm/transformer/ffn_ln.md)
9. [三种 Transformer 架构](docs/llm/transformer/transformer_base_encoder_decoder.md)

## 代码与面试

- 依次手写 [Attention](docs/llm/transformer/attention_code.md)、[多头注意力](docs/llm/transformer/mha_code.md)、[FFN](docs/llm/transformer/fnn_code.md)、[LayerNorm 与残差](docs/llm/transformer/layernorm_residual_code.md)、[Transformer Block](docs/llm/transformer/transformer_block_code.md) 和 [Tiny Transformer](docs/llm/transformer/tiny_transformer_code.md)。
- 用 [Transformer 面试题](docs/interview/llm/transformer_interview.md)检查表达。

## 模型家族与架构演进

- [BERT：Encoder-only](docs/llm/transformer/bert.md)
- [GPT：自回归生成](docs/llm/transformer/gpt_autoregressive.md)
- [T5：Encoder-Decoder](docs/llm/transformer/t5.md)
- [MoE 稀疏专家网络](docs/llm/transformer/moe.md)
- [手撕 MoE-FFN](docs/llm/transformer/moe_ffn_code.md)
- [现代 LLM 改进：RoPE、RMSNorm、SwiGLU、GQA](docs/llm/transformer/modern_llm_improvements.md)
