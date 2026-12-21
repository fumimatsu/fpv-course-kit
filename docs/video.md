# 手元の動画から3DGSを作る / Video to 3DGS

Codex、Claude Code、Gemini CLIなどでこのフォルダを開き、[READMEの依頼文](../README.md)を渡してください。自動読込されない場合は AGENTS.md と本書を指定します。端末とGPUにアクセスできる環境で以下を順に実行します。AIなしでも同じ手順です。

> Read AGENTS.md and docs/video.md. Inspect my private footage, set up the local tools, test a moving clip and review the results. If coverage and held-out renders are satisfactory, train the requested course. Include commands, a comparison sheet and uncertainties. Keep my files local and do not change simulator data.

## 1. 撮影 / Capture

- スマホ1台で始められます。横向き・同じレンズとズームで、ゲートを斜め左右から眺めつつ歩きます。前後両面と支柱の根元、上部、折り返しの上下を押さえ、最後に出発点をもう一度写します。定点から向きを変えるだけでは奥行きの手掛かりが不足します。
- 明るく人の少ない時間に撮ります。撮影中のレンズ切替、デジタルズーム、強い手ぶれ補正、可変クロップを避けます。別の2か所で距離を測り、1つは検証用に控えます。DVRは進行方向の確認用にも残します。
- Walk around both sides of gates, close the loop, keep one fixed lens per take and measure two independent baselines. A stationary pan has insufficient parallax. Use --takes for independent phone clips and --video for a single video or a synchronized lens pair.

## 2. 導入 / Setup

Use a fresh Python 3.11/3.12 virtual environment as in the README. Keep inputs in private/ and outputs in build/. No cloud GPU or API key is needed. Check available storage on the actual output volume. The GPU must work with the installed Vulkan build. Driver changes are a separate system operation.

```sh
python -m pip install -r requirements.txt
python pipeline.py doctor
python pipeline.py install
python pipeline.py doctor
python pipeline.py inspect private/walk.MOV
```

- doctor はPython、依存パッケージ、Spirulaの版、作業先空き容量、任意ツールの有無、取得できればNVIDIAの空きVRAMを表示します。GPUの動作は短区間で確認します。既存の互換版があれば install は不要です。
- install はWindows x64で[公式v2026.11.27](https://github.com/harry7557558/spirula-studio/releases/tag/v2026.11.27)を取得し、ZIPとexeのSHA-256を固定値と照合して .tools/ 内だけに配置します。既存ファイルを上書きしません。オフラインでは同じ公式ZIPを `install --archive private/spirula.zip` に渡します。外部バイナリは配布物に含めません。
- Existing installs on other platforms can be supplied by absolute path via SPIRULA or `--spirula PATH` after doctor, inspect or run. Only Windows x64 was exercised on GPU here. Other versions may change flags and model formats. Never bypass a digest failure.
- FFmpeg/ffprobe は通常不要。デコードエラーなら、信頼できるローカルのFFmpegを `run --ffmpeg PATH` で指定できます。未導入なら仮想環境で `python -m pip install imageio-ffmpeg`、次に `python -c "import imageio_ffmpeg as f;print(f.get_ffmpeg_exe())"` で場所を取得できます。追加のダウンロードです。ffprobeは含まれません。独自の360度投影にはメーカーのスティッチ処理を使います。SuperSplat等の閲覧・編集ソフトは任意です。ドライバー・メーカーアプリ・ゲームは自動導入しません。

## 3. 投影形式を選ぶ / Choose one input recipe

Choose a moving segment with a gate. Times below are **seconds from clip start**, change them for your footage. Default smoke uses up to 25 s, maximum 30 s. Start with 2–4 sampled frames/s. Use a smaller --skip for faster motion. Inspect suggests a stride for 3 fps. At least 12 extracted JPEGs per lens are needed by the Kit.

```sh
# Phone, action camera in linear mode, or conventional video
python pipeline.py run --video private/walk.MOV --start 44 --end 59 --skip 15 --out build/phone
# Full 360 x 180 degree panorama, stitched by a vendor tool to 2:1 H.264 MP4
python pipeline.py run --video private/panorama.mp4 --projection equirect --skip 10 --out build/pano
# Two matching back-to-back lens files from one take
python pipeline.py run --video private/front.insv private/back.insv --projection dual --skip 15 --out build/pair
# Experimental native GoPro MAX or a single unrectified fisheye
python pipeline.py run --video private/max.360 --projection gopro360 --out build/max
python pipeline.py run --video private/wide.mp4 --projection fisheye --out build/fish
```

- 通常のiPhone MOVは1本でOK。縦向きは抽出結果を確認し、必要時だけ --rotate 90 / 180 / 270 を指定。2:1の通常画角なら明示的に --projection normal を使います。
- Insta360、DJI、GoProなどは、メーカー側で全天球の正距円筒図法に変換した2:1動画が共通の入口です。VR180、リフレーム済みの平面動画、魚眼が横に2個並ぶ映像は別形式です。縦横比だけで投影は決まりません。単一の独自生ファイルを無理に通常映像として処理しません。GoPro MAXの直接変換と単眼魚眼は実機未検証です。
- For a pair check simultaneous motion manually. Equal dimensions, rates and frame IDs cannot prove synchronization. A one-frame duration difference is clipped to overlap. Use --imu only with supported telemetry. Check capture.jpg for orientation and scene identity. Optional --masks DIR expects grayscale PNGs matching every extracted JPEG stem and size, black for excluded regions, white for valid pixels. Use DIR/cam0/clip and DIR/cam1/clip for paired material. Prepare masks on a separate run, then repeat into a new folder. Do not reuse a different rig's mask.

### 複数の通常動画 / Independent takes

```sh
python pipeline.py run --takes private/a.mov private/b.mov private/c.mov --skip 20 --out build/takes-test
python pipeline.py run --takes private/a.mov private/b.mov private/c.mov --skip 20 --stage pilot --out build/takes
```

同じ設営を別々に撮った通常動画を2本以上指定します。動画をつなぐには、異なるテイク間にも同じ静止物が複数写っている必要があります。短いテストでは共通の目印がある部分を選びます。冒頭だけに共通部分がない場合は、試験用の短い動画を別途切り出してください。実行後は capture.jpg、takes.json、registration.json で撮影区間ごとに確認してください。個別マスクは take000/、take001/ の順です。

Each take gets a separate camera calibration and sequence in a joint SfM run. Times and stride apply to every take, so sampling density varies with frame rate. Smoke samples up to 25 s per take by default. Use overlapping segments to test, and check the full data again before accepting the result. Disconnected reconstructions and any take below 95% stop training. Matching an entire course in one model still needs visual verification against repeated gates. For previously processed multi-take data, reuse the pilot data directory with --dataset. [Detect and review gate candidates](gates.md) after training and scale calibration.

## 4. 判定と再試行 / Review before spending GPU time

1. Inspect capture.jpg and registration.json. Each lens must register at least 95% in one reconstruction. This is a screening heuristic. Look at missing filenames for consecutive gaps, repeated gates and loop closure. A broken area can hide inside a high global score. If blocked, test a moving segment, increase overlap, mask passers-by, or recapture. Avoid weakening thresholds to force success.
2. Check model/model.ply (Y-up), quality.json and review.jpg. Left is held-out reference, right is the render. The sheet shows up to four lowest SSIM views, the middle and best, deduplicated. Panoramic views may be split, so the view count differs from the number of frames. Compare plain PSNR/SSIM and, when available, masked scores using the same capture, split, resolution and masks. A 420-step preview checks operation. Do not rank cameras across scenes.
3. Check posts for doubling, sharpness of both edges, floating fragments, moving people and seams. Review other angles in model/eval-* as needed. When sharing, review consent and redact faces and filenames. Keep commands.jsonl and logs private. A coding agent may send selected context to its provider.
4. Exit 0 with visual_review_required means inspect the evidence. Exit 2 with hold indicates missing comparison images, export count differences or an explicit --min-psnr / --min-ssim floor missed on unmasked averages. Compare PLY header and run.json and check the exporter before accepting any discrepancy. Exit 1 indicates a failed operation. Read the corresponding stage log. Always retry with a new --out.
5. Reprojection error in pixels does not measure physical scale. Check gauge, known distances, ground, a withheld baseline and DVR travel direction independently. Use [plan.py and measurement tools](../README.md) after orientation review. A PLY alone has no reliable gate order or collision model. Document unknown scale. Do not label a track ready to fly from image scores.

## 5. 拡大 / Scale up

Only proceed within the requested compute scope after the short run. For pilot and full, omitting --end processes the remainder. A pilot below uses the entire video. Reusing its data saves extraction and SfM, while training starts again. A smoke dataset contains only the short clip. Keep the original data directory intact.

```sh
python pipeline.py run --stage pilot --video private/walk.MOV --skip 20 --out build/pilot
python pipeline.py run --stage full --dataset build/pilot/data --out build/full
python pipeline.py assess --model build/full/model --out build/review
```

| Stage | Steps | Max resolution | Splat cap |
|---|---:|---:|---:|
| smoke | 420 | 768 | 150,000 |
| pilot | 5,700 | 1,536 | 1,700,000 |
| full | 36,000 | 2,048 | 3,300,000 |

These are starting profiles, not VRAM guarantees. If memory is tight, stop competing GPU tasks or try a smaller representative segment. Avoid blind full retries. assess reads an existing Spirula model directory with run.json, metrics.json, evaluation images and a same-name binary PLY. It cannot recover held-out scores from a standalone PLY.
