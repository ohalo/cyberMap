---
title: Mac Studio 做 AI 视频：全程无报错，画面却是噪声
date: 2026-12-21
category: AI 视频
tags: Mac Studio,MPS,Wan2.1,ComfyUI,踩坑
summary: Wan2.1 在 M3 Ultra 上的踩坑实录：静默噪声、精度陷阱与发虚之谜，全程无报错但画面坏掉。
slug: 36-mps-video-pitfalls
order: 36
---
## 结论先行

在 Mac Studio M3 Ultra 上用 ComfyUI 跑 Wan2.1 图生视频，我踩到一类**最贵的坑**：采样正常结束、VAE 解码正常、MP4 正常写出 3MB+，用 ffmpeg 探查一切正常，**全程没有一个 Python 异常**——只有画面是坏的。

这类"无报错但结果错"的问题，排查成本极高，因为所有日志都指向"成功"。

本文把三个叠加原因、一套排查方法论、以及一个诚实到不太好看的结论全部摊开：**Wan2.1 14B 在 MPS 上的"发虚"问题，我到最后也没彻底解决**，最后换到 Wan2.2 5B 才走通。如果你也在这条路上，希望这篇能帮你少走几小时弯路。

## 环境先摆出来

| 项 | 值 |
|---|---|---|
| 硬件 | Mac Studio M3 Ultra，256GB 统一内存 |
| ComfyUI | 0.42.1（独立版 mac-mps） |
| Python | .venv，3.13.12 + torch 2.12.1 |
| 视频模型 | Wan2.1 i2v 480p 14B bf16（32.8GB） |
| 设备 | MPS |

为什么不用纯文生视频？长篇连续剧里人物会"换脸"。先用 FLUX 把形象定死成关键帧，再让 Wan2.1 只负责"动起来"，人物才能跨镜一致。

## 第一关：fp8 权重直接崩，别浪费几十 GB 下载

Mac 的 MPS 后端**不支持 fp8（Float8_e4m3fn）**。任何 fp8 权重加载即崩：

```
TypeError: Trying to convert Float8_e4m3fn to the MPS backend
but it does not have support for that dtype
```

崩在 comfy_kitchen 的 eager backend 的 `_op_dequantize_fp8`。

**规则很简单：下载前先看文件名后缀**，`_fp8_scaled` / `_fp8_e4m3fn` 一律跳过。Wan2.1 14B 下 `bf16`（32.8GB），FLUX 下 `flux1-dev.safetensors`（23.8GB）而不是 fp8 版。

顺带两个下载坑：

- hf-mirror 对同一文件每次返回不同 etag，官方 `hf download` 的续传会失效。自己发 HTTP `Range` 请求分片并行，单连接 11.7 MB/s → 8 段约 30 MB/s。
- `black-forest-labs/*` 在 hf-mirror 上是 403 门控，改用 `Comfy-Org/*` 打包版。

## 第二关：静默噪声——三个原因叠加，缺一不可

这是最核心的一关。症状非常有迷惑性：采样、解码、写文件全成功，画面却是彩色噪声。查下来是**三个独立原因叠加**，只解一个都没用。

### 原因一：默认 attention 在 MPS 上精度退化（主因）

后端启动日志有一行很容易忽略的提示：

```
[INFO] Using sub quadratic optimization for attention, if you have memory
or speed issues try using --use-split-cross-attention
```

默认的 sub-quadratic attention 在 MPS 上算长序列会失真。加上 `--use-split-cross-attention` 后，13 帧 / 6 步立刻从噪声变正常：

| 配置 | 结果 |
|---|---|
| 13帧 / 6步 / 默认 attention | ❌ 噪声 |
| 13帧 / 6步 / split-cross-attention | ✅ 正常 |

### 原因二：序列长度上限

序列长度 = latent 帧数 × (H/16) × (W/16)。在 832×480 下：

| 帧数 | 序列长度 | 结果 |
|---|---|---|
| 9 帧 | 4680 | ✅ |
| 13 帧 | 6240 | ✅ |
| 25 帧 | 10920 | ❌ |
| 49 帧 | 20280 | ❌ |

所以长视频必须**分段生成**：13 帧一段（0.81 秒），全部提交进队列，再用 ffmpeg 拼成整镜。

### 原因三：关键帧构图必须适配 CLIP 的 center 裁剪

`WanVideoClipVisionEncode` 的 `crop="center"` 会把关键帧裁成 224×224 再喂给 CLIP（日志里 `Clip embeds shape: [1, 257, 1280]`，257 = 1 + 16×16 patches）。

对俯瞰远景、密集屋顶这类没有主体的高频纹理图，裁完 CLIP 只看到一片乱码纹理，产生的 `clip_embeds` 毫无语义。而 Wan2.1 I2V 的输入是 latent(16) + mask(4) + clip_context(16) = 36 通道，clip_context 直接拼进 latent 一起去噪——垃圾条件污染整个 latent，解出来就是噪声。

| ❌ 会失败 | ✅ 能成功 |
|---|---|
| 俯瞰远景、密集屋顶/人群/森林 | 中景或近景，有明确主体 |
| 主体在画面边缘 | 主体居中 |
| 高频重复纹理铺满画面 | 有大块低频区域（雪地、天空、地面） |

## 第三关：float64 精度陷阱——改对了没报错，改错了也没报错

MPS 不支持 float64 tensor，但**支持 float32 的 `view_as_complex`（complex64）**。修 MPS 的 float64 报错时，最直觉的做法是把文件里所有 `torch.float64` 换成 `torch.float32`——**这是个陷阱**。

我踩过：采样和 VAE 解码全程无报错，输出却是彩色噪声。实测 RoPE 误差 **6.21**，而信号量级只有 **4.35**——数值彻底崩了。

正确做法是误差 **2.7e-7** 的写法：频率表（角度表）在 CPU 上用 float64 精确算完，转 complex64 再上设备；只有参与复数乘法的中间量降到 float32。

```python
# rope_params：角度表 CPU float64 精确算 → complex64 上设备
freqs = torch.outer(torch.arange(max_seq_len, dtype=torch.float64), inv_theta_pow)
freqs = torch.polar(torch.ones_like(freqs), freqs)
return freqs.to(torch.complex64)

# rope_apply：只有参与复数乘法的 x 降 float32
x_i = torch.view_as_complex(x[i, :seq_len].to(torch.float32).reshape(seq_len, n, -1, 2))
```

**教训**：改完模型代码一定要抽帧看画面。数值精度问题不会抛异常，只会静默产出噪声。

## 第四关：更隐蔽的"发虚"——这个我没解决

上面的噪声问题有明确解法。但还有一个更隐蔽的问题，我到最后也没彻底搞定：**画面不是噪声，是"发虚"**——构图和动作都对，就是细节糊掉。

判定方法不是"看着糊"，而是量化：

- 视频第 0 帧 ≠ 输入的关键帧：MAD 60，清晰度（拉普拉斯方差）**88 vs 1507**；
- VAE 单独还原关键帧却能到 **877**——说明问题出在视频链路，不在 VAE。

我把能想到的变量全排除了一遍：步数（12/24/32）、CFG（1/5）、RoPE（comfy/default）、调度器（dpm++_sde/unipc）、注意力（split-cross/默认）、`--force-fp16`（必须保留，去掉更糟）——全部无效，仍然糊。

推测是参考图的**像素级条件未真正注入**，只有 CLIP 语义在起作用。这是个诚实的未解问题，我没有硬凑一个结论。

**转机在 Wan2.2**：本地已有的 `wan2.2_ti2v_5B_fp16.safetensors` 是 MPS 上更现实的路径——快约 3 倍、原生 ComfyUI 节点、官方工作流 20–30 步就清晰，仅缺一个 VAE 文件。如果现在才开始做，我会直接从 5B 起步。

## 性能基准（M3 Ultra / MPS / Wan2.1 14B bf16 / 832×480 / 16fps）

| 配置 | 耗时/镜 | 30秒成片（6镜） |
|---|---|---|
| 20 步 × 81 帧 | 45–55 分钟 | — |
| 12 步 × 49 帧 | 33 分钟 | 3.3 小时 |
| 10 步 × 49 帧 | ~18 分钟 | 1.8 小时 ✅ 推荐 |
| 4 步 × 9 帧（验证用） | 4.5 分钟 | — |

时间约等于步数 × 帧数，**降规格是最有效的提速手段**。短片拼接时用 ffmpeg `setpts` 变速补足时长，比多生成帧便宜得多。

判断是不是卡死：ComfyUI 在 MPS 上不打进度条，用 GPU 占用看——

```
ioreg -r -d 1 -c AGXAccelerator | grep -o '"Device Utilization %"=[0-9]*'
```

100% 就是在算，不是卡死。

## 三条纪律（比结论更重要）

1. **改完模型/工作流代码，一定抽帧看画面。** "无报错"≠"结果正确"。用 ffmpeg 抽第一帧和最后一帧出来看。

2. **跑最小规格验证（9 帧 / 4 步，约 4.5 分钟）确认链路通，再投入完整生成。** 一镜完整生成 20 分钟，关键帧重生成只要 1–2 分钟——先花小钱验证。

3. **每一步只改一个变量，其余全部固定。** 那次排查的实验矩阵是 8 组（CHK/E1/E3/E4/E5/E8/NOCACHE/seg00），每组只动一个变量。已经排除的原因（T-Cache 累积误差、关键帧质量、fp8、RoPE、工作流参数、节点连接）就别再重复查。

## 写在最后

本地做 AI 视频，和本地跑大模型是两种完全不同的难度。大模型出问题的地方，日志通常会告诉你；视频生成出问题，日志会告诉你"成功"，然后给你一段坏画面。

**唯一可靠的验证方式，是把画面抽出来，用眼睛和指标看。** 这条纪律，比任何参数调优都值钱。

---

*本文数据来源：Mac Studio M3 Ultra 本地实测记录与技术手册（2026-10）。所有数字均为本机实测，未引用第三方基准。*
