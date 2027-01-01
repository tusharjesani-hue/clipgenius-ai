
import os, re, tempfile, subprocess, uuid
from pathlib import Path
import gradio as gr

MODEL_NAME = os.getenv("WHISPER_MODEL", "tiny")

def cmd(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or "Processing command failed")[-1800:])
    return p.stdout

def duration(path):
    return float(cmd(["ffprobe","-v","error","-show_entries","format=duration",
                      "-of","default=noprint_wrappers=1:nokey=1",str(path)]).strip())

def transcribe(path):
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
    segments, info = model.transcribe(path, vad_filter=True)
    data = [{"start":float(s.start),"end":float(s.end),"text":s.text.strip()} for s in segments]
    return data, getattr(info,"language","unknown")

def score(text):
    words = ["why","how","secret","mistake","actually","crazy","important","best","worst",
             "because","imagine","truth","problem","story","learn","never","first"]
    t=text.lower()
    return round(min(len(text)/100,2) + sum(.4 for w in words if w in t)
                 + min(text.count("?")*.2,.6) + min(text.count("!")*.2,.6),2)

def srt_stamp(sec):
    ms=int(max(0,sec)*1000)
    h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def build_srt(segs,start,end,path):
    rows=[]; n=1
    for s in segs:
        if s["end"]<=start or s["start"]>=end: continue
        a=max(0,s["start"]-start); b=min(end,s["end"])-start
        if b>a and s["text"]:
            rows.extend([str(n),f"{srt_stamp(a)} --> {srt_stamp(b)}",s["text"],""])
            n+=1
    Path(path).write_text("\n".join(rows),encoding="utf-8")

def make_clips(video, clip_len, clip_count, progress=gr.Progress()):
    if video is None: raise gr.Error("Upload a video first.")
    source = video if isinstance(video,str) else video.name
    work = Path(tempfile.mkdtemp(prefix="clipgenius_"))
    try:
        progress(0.05,desc="Checking video…")
        total=duration(source)
        progress(0.12,desc="Transcribing speech with AI… (CPU processing can take a while)")
        segs,lang=transcribe(source)
        if not segs: raise gr.Error("No speech detected. Try a video with clear, clear spoken audio.")
        step=max(8,int(clip_len)*.55)
        candidates=[]; pos=0.0
        while pos < max(1,total-2):
            end=min(total,pos+int(clip_len))
            text=" ".join(s["text"] for s in segs if s["end"]>pos and s["start"]<end)
            if len(text.split())>=5:
                candidates.append((pos,end,text,score(text)))
            pos+=step
        if not candidates:
            candidates=[(max(0,total-int(clip_len)),total," ".join(s["text"] for s in segs),1)]
        candidates.sort(key=lambda x:x[3],reverse=True)
        chosen=[]
        for c in candidates:
            if all(abs(c[0]-x[0])>int(clip_len)*.65 for x in chosen):
                chosen.append(c)
            if len(chosen)>=int(clip_count): break
        outputs=[]
        for i,(start,end,text,sc) in enumerate(chosen,1):
            progress(0.2+0.75*i/max(1,len(chosen)),desc=f"Rendering clip {i} of {len(chosen)}…")
            out=work/f"clip_{i}.mp4"; sub=work/f"clip_{i}.srt"
            build_srt(segs,start,end,sub)
            # Center-crop vertical output. Face-aware tracking is not included in this starter.
            vf="crop='if(gt(ih*9/16,iw),iw,ih*9/16)':'if(gt(ih*9/16,iw),iw*16/9,ih)':(iw-ow)/2:(ih-oh)/2,scale=720:1280"
            if sub.stat().st_size:
                subpath=str(sub).replace("\\","/").replace(":","\\:")
                vf+=f",subtitles='{subpath}'"
            cmd(["ffmpeg","-y","-ss",str(start),"-i",str(source),"-t",str(end-start),
                 "-vf",vf,"-c:v","libx264","-preset","ultrafast","-crf","27",
                 "-c:a","aac","-b:a","128k","-movflags","+faststart",str(out)])
            title=re.sub(r"\s+"," ",text).strip()
            outputs.append((str(out),f"Clip {i} · score {sc} · {title[:95]}"))
        return outputs, f"Done! Created {len(outputs)} clips. Detected language: {lang}. This is a transcript-based MVP, so review clips before publishing."
    except gr.Error:
        raise
    except Exception as e:
        raise gr.Error(f"Could not process this video: {e}")

with gr.Blocks(theme=gr.themes.Soft(primary_hue="violet", neutral_hue="slate"),
               title="ClipGenius AI") as demo:
    gr.Markdown("""
    # ✦ ClipGenius AI
    ### Turn long videos into short clips.
    Upload a podcast, interview or video. AI transcribes the speech, ranks candidate moments and renders vertical clips with subtitles.

    **Free community demo · CPU processing · Please be patient with longer videos.**
    """)
    with gr.Row():
        with gr.Column(scale=2):
            video=gr.Video(label="Upload your video",sources=["upload"], format="mp4")
            with gr.Row():
                length=gr.Radio([15,30,45,60],value=30,label="Clip length (seconds)")
                count=gr.Slider(1,5,value=3,step=1,label="Number of clips")
            run=gr.Button("✦ Generate clips",variant="primary")
        with gr.Column(scale=1):
            gr.Markdown("""
            **What this version does**
            - Speech transcription using Whisper
            - Finds candidate moments from transcript
            - Makes vertical 9:16 clips
            - Burns subtitles into the video
            - Lets you download MP4 files

            **Current limitations**
            - CPU processing can be slow
            - Center crop, not face tracking
            - Highlight scoring is heuristic, not a guarantee of virality
            - No user accounts or permanent project storage
            """)
    gallery=gr.Gallery(label="Your generated clips",columns=3,height="auto",object_fit="contain")
    status=gr.Markdown()
    run.click(make_clips,[video,length,count],[gallery,status])
    gr.Markdown("Only upload videos you own or have permission to edit. Use music you have rights to.")

demo.queue(max_size=2).launch(
    server_name="0.0.0.0",
    server_port=int(os.environ.get("PORT", 7860))
)
