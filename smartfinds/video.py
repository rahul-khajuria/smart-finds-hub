"""Render a vertical product explainer locally with FFmpeg + eSpeak NG.

This is a free motion-graphics/voiceover pipeline, not photorealistic lip-sync.
Supply a licensed product image and the approved Riya portrait as --avatar.
"""
import argparse, shutil, subprocess, tempfile
from pathlib import Path

def run(cmd):
    subprocess.run(cmd, check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--product-image", required=True)
    ap.add_argument("--avatar", required=True, help="Approved Riya portrait image")
    ap.add_argument("--output", required=True)
    ap.add_argument("--voice", default="en")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    args=ap.parse_args()
    ffmpeg=shutil.which("ffmpeg"); tts=shutil.which("espeak-ng") or shutil.which("espeak")
    if not ffmpeg: raise SystemExit("FFmpeg is required. Install it locally first.")
    if not tts: raise SystemExit("eSpeak NG is required for free offline narration.")
    product=Path(args.product_image).resolve(); avatar=Path(args.avatar).resolve(); output=Path(args.output).resolve()
    if not product.is_file() or not avatar.is_file(): raise SystemExit("Product image or Riya avatar file not found.")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav=Path(tmp)/"voice.wav"
        run([tts,"-v",args.voice,"-s","150","-w",str(wav),args.script])
        # Vertical composition: product fills frame, Riya portrait appears in a rounded-ish
        # circular crop approximation at the bottom-right, with readable title overlay.
        vf=(f"[0:v]scale={args.width}:{args.height}:force_original_aspect_ratio=increase,"
            f"crop={args.width}:{args.height},boxblur=18:1[bg];"
            f"[0:v]scale={int(args.width*.82)}:{int(args.height*.58)}:force_original_aspect_ratio=decrease,"
            f"pad={int(args.width*.84)}:{int(args.height*.60)}:(ow-iw)/2:(oh-ih)/2:color=white[product];"
            f"[bg][product]overlay=(W-w)/2:(H-h)/2-120[scene];"
            f"[1:v]scale={int(args.width*.30)}:-1[riya];"
            f"[scene][riya]overlay=W-w-45:H-h-220,"
            f"drawbox=x=0:y=0:w=iw:h=230:color=black@0.55:t=fill,"
            f"drawtext=text='{args.title.replace(chr(39), chr(92)+chr(39))[:70]}':"
            f"fontcolor=white:fontsize=54:x=55:y=70:box=0,"
            f"drawtext=text='Smart Finds Hub  |  Affiliate':fontcolor=white@0.9:"
            f"fontsize=27:x=55:y=h-95[outv]"
        )
        run([ffmpeg,"-y","-loop","1","-i",str(product),"-loop","1","-i",str(avatar),
             "-i",str(wav),"-filter_complex",vf,"-map","[outv]","-map","2:a:0",
             "-shortest","-t","60","-r","30","-c:v","libx264","-pix_fmt","yuv420p",
             "-c:a","aac","-b:a","128k","-movflags","+faststart",str(output)])
    print(f"Created {output}")

if __name__=="__main__": main()
