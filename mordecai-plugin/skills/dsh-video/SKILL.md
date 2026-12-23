---
name: dsh-video
description: 素材成片：照片/视频片段/音频 → 真正的 mp4（转场、Ken Burns 推拉、中文字幕烧录、BGM 与旁白混音自动避让、竖屏或横屏、封面帧与 SRT）。出的是能直接发平台的成片，不是脚本。
whenToUse: 用户说「把这些照片做成视频 / 剪个短片 / 素材做成竖屏视频 / 加字幕和配乐出片 / 帮我出个 mp4」时调用。
---

# 素材成片（dsh-video）

一句话：**给一个素材目录和一份 JSON，就能得到一条带转场、字幕、配乐的 mp4。** 渲染在本机 proot 里跑，不上传、不依赖云服务。

## 能做 / 不能做

能做：
- 图片序列 → 推拉（Ken Burns）或左右平移，交叉转场（xfade 全部类型），按场景配字幕。
- 视频片段 → 裁切（trim）、统一画幅/帧率、拼接、和图片混排。
- 音频 → BGM 循环补齐 + 淡入淡出；有旁白时 BGM 自动压下去（sidechain ducking）。
- 输出 9:16 / 16:9 / 1:1 任意偶数尺寸，H.264 + AAC、`+faststart`。
- 顺手给：封面 jpg、指定时刻静帧 png、可选 SRT。

不能做：
- 不生成画面（不做文生图/文生视频）；素材必须是现成的。
- 不做「自动挑片段/自动卡点」这类语义剪辑，时间轴由 manifest 决定。
- 不做去水印、不做超分修复。
- 不读 HEIC：`inventory.mjs` 直接跳过 `.heic`。

## 依赖（都已就位）

- ffmpeg 6.1 **只在 proot Alpine 里**：`/data/user/0/com.deepseek.harness/files/work/linux/run.sh ffmpeg ...`
- libass + fontconfig + `Noto Sans CJK SC` 齐全（中文字幕靠它烧）。
- Node ≥ 20。

## 三步流程

### 1. 盘点素材

```sh
SK=/data/user/0/com.deepseek.harness/files/payload/dshhome/skills/dsh-video
node "$SK/scripts/inventory.mjs" /sdcard/某目录 --width 720 --height 1280 --out /sdcard/某目录/draft.json
```

### 2. 改 manifest（或直接手写）

```json
{
  "output": "./videos/demo.mp4",
  "width": 720, "height": 1280, "fps": 30,
  "scenes": [
    { "src": "/sdcard/素材/01.jpg", "duration": 2.2, "motion": "in",    "text": "第一句" },
    { "src": "/sdcard/素材/02.mp4", "duration": 3.0, "trim": 1.5 },
    { "src": "/sdcard/素材/03.jpg", "duration": 2.0, "motion": "left",  "text": "第二句\n可以换行" }
  ],
  "transition": { "type": "fade", "duration": 0.5 },
  "audio": { "bgm": "/sdcard/素材/bgm.mp3", "volume": 0.4, "duck": true },
  "style": { "fontSize": 46, "marginV": 96 },
  "srt": true
}
```

### 3. 渲染

```sh
node "$SK/scripts/render.mjs" /sdcard/某目录/manifest.json
```

## 坑（都踩过）

1. **ffmpeg 不在宿主 PATH**。一律经 `work/linux/run.sh` 调。
2. **filtergraph 的 label 只能被消费一次**。旁白要同时喂 sidechain 和 amix 时必须 `asplit=2`。
3. **图片加缩放用单帧 + `zoompan d=N`**，别再叠 `-loop`。
4. **xfade 要求两端同尺寸、同帧率、同 pix_fmt**。
5. **manifest 的 src 要绝对路径**。
6. **视频素材短于 duration 会被自动截短**。
7. **片长 = Σ duration − 转场时长 ×（场景数−1）**。
8. **省流量的顺序**：先 720×1280 / `preset=ultrafast` / `crf=26` 出预览，定稿再 1080p / crf 21。
9. **一次只跑一个渲染**。
10. **输出后缀必须 `.mp4`**。
11. **相册里没立刻看到**：媒体库有延迟。
12. **照片方向**：个别手机照片带 EXIF 方向，用 `"rotate":90` 转正。
