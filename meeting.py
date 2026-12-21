"""회의 첨부 자료, 로컬 음성 변환, 학교 LLM 회의록 작성."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
from shutil import copyfile
from uuid import uuid4

import gradio as gr
import numpy as np
from docx import Document
from faster_whisper import WhisperModel
from pptx import Presentation
from pypdf import PdfReader

from llm import ask_role


TEXT_FILES = [".txt", ".md", ".csv", ".pdf", ".docx", ".pptx"]
AUDIO_FILES = [".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm", ".mp4"]
MODEL_PATH = Path(__file__).resolve().parent / "speech_model"
RECORDINGS_PATH = Path(__file__).resolve().parent / "recordings"
MEETING_ROLE = """너는 한국어 회의록 작성 비서야. 제공된 자료와 실제 발언을 바탕으로
다음 JSON 형식으로만 회의록을 작성해.
{
  "summary": "회의의 핵심을 간결하게 요약",
  "discussion": ["주요 논의 사항"],
  "decisions": ["실제로 확정된 결정 사항"],
  "todos": [{"task": "할 일", "owner": "담당자", "due": "기한"}],
  "open_questions": ["확인이 필요한 사항"]
}
회의에 없는 사실, 참석자, 할 일을 지어내지 마. 담당자나 기한이 명시되지 않은 경우에는
"미정"으로 표시해. 기한은 기록에 나온 표현 그대로 써. 결정이나 할 일이 없으면 해당 목록은
빈 배열로 반환해. 아직 확정되지 않은 내용은 논의 사항 또는 확인이 필요한 사항으로 구분해."""


@lru_cache(maxsize=1)
def speech_model():
    # 녹음 자체는 PC 안에서 텍스트로 변환한다.
    return WhisperModel(str(MODEL_PATH), device="cpu", compute_type="int8", cpu_threads=4)


def transcribe(audio):
    if isinstance(audio, np.ndarray) and (not audio.size or np.max(np.abs(audio)) < 0.003):
        return ""
    segments, _ = speech_model().transcribe(audio, language="ko", beam_size=1,
                                           vad_filter=False, condition_on_previous_text=False)
    return " ".join(segment.text.strip() for segment in segments).strip()


def read_file(file):
    path = Path(file)
    suffix = path.suffix.lower()
    if suffix in AUDIO_FILES:
        return transcribe(str(path))
    if suffix == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    if suffix == ".docx":
        doc = Document(path)
        lines = [paragraph.text for paragraph in doc.paragraphs]
        lines.extend(" | ".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows)
        return "\n".join(lines)
    if suffix == ".pptx":
        slides = Presentation(path).slides
        return "\n".join(shape.text for slide in slides for shape in slide.shapes if shape.has_text_frame)
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="cp949")


def import_files(files, current):
    results = [current.strip()] if current.strip() else []
    messages = []
    for file in files or []:
        name = Path(file).name
        try:
            content = read_file(file).strip()
            if content:
                results.append(f"[첨부: {name}]\n{content}")
                messages.append(f"{name} 불러오기 완료")
            else:
                messages.append(f"{name}에서 읽을 수 있는 텍스트가 없습니다.")
        except Exception:
            messages.append(f"{name}을 읽지 못했습니다. 파일의 형식을 확인해 주세요.")
    return "\n\n".join(results), "\n\n".join(messages) or "첨부 파일을 선택해 주세요."


def write_minutes(material, transcript):
    if not material.strip() and not transcript.strip():
        return "회의 자료를 첨부하거나 음성을 녹음해 주세요.", "", [], ""
    prompt = f"[회의 자료]\n{material}\n\n[회의 발언 기록]\n{transcript}"
    if len(prompt) > 50000:
        return "회의 자료가 너무 깁니다. 회의를 구간별로 나누어 회의록을 작성해 주세요.", "", [], ""
    try:
        answer = ask_role(MEETING_ROLE, prompt)
    except Exception:
        return "회의록 생성에 실패했습니다. 학교 AI 연결을 확인하고 다시 시도해 주세요.", "", [], ""
    try:
        data = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])
        for field in ("discussion", "decisions", "todos", "open_questions"):
            if not isinstance(data[field], list):
                raise ValueError("잘못된 회의록 형식")
        decisions = "\n".join(f"- {item}" for item in data["decisions"]) or "확정된 결정 사항이 없습니다."
        todos = [[str(item["task"]), str(item.get("owner") or "미정"), str(item.get("due") or "미정")]
                 for item in data["todos"] if item.get("task")]
        discussion = "\n".join(f"- {item}" for item in data["discussion"]) or "기록 없음"
        questions = "\n".join(f"- {item}" for item in data["open_questions"]) or "기록 없음"
        extra = f"### 주요 논의 사항\n{discussion}\n\n### 확인이 필요한 사항\n{questions}"
        return str(data["summary"]), decisions, todos, extra
    except (ValueError, TypeError, AttributeError, KeyError):
        # 정해진 형식으로 반환되지 않으면 AI의 원문을 그대로 표시한다.
        return answer or "회의록이 생성되지 않았습니다.", "표시할 결정 사항을 추출하지 못했습니다.", [], ""


def process_recording(audio_file, material):
    """Gradio가 WAV로 변환한 녹음 파일을 저장한 후 회의록을 작성한다."""
    unchanged = (gr.skip(),) * 6
    if not audio_file:
        return *unchanged, "먼저 녹음하거나 음성 파일을 업로드해 주세요."
    try:
        RECORDINGS_PATH.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved = RECORDINGS_PATH / f"meeting_{timestamp}_{uuid4().hex[:8]}.wav"
        copyfile(audio_file, saved)
    except OSError:
        return *unchanged, "녹음 파일을 저장하지 못했습니다. 다시 시도해 주세요."

    try:
        transcript = transcribe(str(saved))
    except Exception:
        return str(saved), gr.skip(), *((gr.skip(),) * 4), "WAV 파일은 저장했지만 음성을 변환하지 못했습니다."
    if not transcript.strip():
        return str(saved), gr.skip(), *((gr.skip(),) * 4), "WAV 파일을 저장했습니다. 인식할 수 있는 발언이 없었습니다."
    results = write_minutes(material, transcript)
    return str(saved), transcript, *results, "WAV 저장, 음성 변환 및 회의록 작성이 완료되었습니다."


def initial_recording():
    return {"pending": np.empty(0, dtype=np.float32), "transcript": "", "seconds": 0.0,
            "last_minutes": 0.0, "last_transcript": ""}


def begin_recording(transcript):
    state = initial_recording()
    state["transcript"] = transcript.strip()
    return state, "녹음 중 · 말씀하시면 잠시 후 발언이 기록됩니다."


def normalize_audio(audio):
    rate, samples = audio
    if np.issubdtype(samples.dtype, np.integer):
        samples = samples.astype(np.float32) / max(abs(np.iinfo(samples.dtype).min), np.iinfo(samples.dtype).max)
    else:
        samples = samples.astype(np.float32)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if rate != 16000 and len(samples):
        samples = np.interp(np.arange(round(len(samples) * 16000 / rate)) * rate / 16000,
                            np.arange(len(samples)), samples).astype(np.float32)
    return samples


def append_speech(state, audio):
    text = transcribe(audio)
    if text:
        state["transcript"] = "\n".join(filter(None, [state["transcript"], text]))


def stream_audio(audio, state, material, automatic):
    unchanged = (gr.skip(),) * 4
    if audio is None:
        return state, state["transcript"], *unchanged, "마이크 입력을 기다리고 있습니다."
    try:
        samples = normalize_audio(audio)
        state["pending"] = np.concatenate([state["pending"], samples])
        state["seconds"] += len(samples) / 16000
        # 짧은 음절 하나씩 처리하는 대신 약 5초 분량씩 인식한다.
        if len(state["pending"]) >= 80000:
            append_speech(state, state["pending"])
            state["pending"] = np.empty(0, dtype=np.float32)
        updated = unchanged
        if automatic and state["seconds"] - state["last_minutes"] >= 60 and state["transcript"] != state["last_transcript"]:
            updated = write_minutes(material, state["transcript"])
            state["last_minutes"] = state["seconds"]
            state["last_transcript"] = state["transcript"]
        return state, state["transcript"], *updated, f"녹음 중 · {int(state['seconds'])}초 기록"
    except Exception:
        return state, state["transcript"], *unchanged, "음성 인식 오류가 발생했습니다. 마이크 및 음성 모델을 확인해 주세요."


def finish_recording(state, material, automatic):
    unchanged = (gr.skip(),) * 4
    try:
        if state["pending"].size:
            append_speech(state, state["pending"])
            state["pending"] = np.empty(0, dtype=np.float32)
    except Exception:
        return state, state["transcript"], *unchanged, "남은 음성을 변환하지 못했습니다. 기존 발언을 확인해 주세요."
    minutes = write_minutes(material, state["transcript"]) if automatic else unchanged
    return state, state["transcript"], *minutes, "녹음 종료 · 발언 기록을 확인해 주세요."


def meeting_panel():
    """기본형과 학습 카드형에 같은 회의 기능을 제공한다."""
    gr.Markdown("## 회의 기록\n회의 자료와 한국어 음성을 기록하고 AI로 회의록을 정리하세요.")
    with gr.Row():
        with gr.Column():
            files = gr.File(label="회의 자료 또는 녹음 파일 첨부", file_count="multiple", file_types=TEXT_FILES + AUDIO_FILES)
            attach = gr.Button("파일 내용 불러오기")
            file_status = gr.Markdown()
            material = gr.Textbox(label="회의 자료 및 메모", lines=8, placeholder="첨부한 내용이 여기에 표시됩니다.")
            mic = gr.Audio(sources=["microphone"], type="numpy", streaming=True, format="wav", buttons=["download"], label="실시간 회의 녹음")
            automatic = gr.Checkbox(label="녹음 중 60초마다 회의록 자동 갱신 및 종료 시 자동 작성", value=True)
            status = gr.Markdown("녹음 버튼을 눌러 마이크 사용을 허용하세요.")
            with gr.Accordion("녹음 파일 만들기 / 업로드", open=True):
                recording = gr.Audio(sources=["microphone", "upload"], type="filepath", format="wav",
                                     label="새 회의 녹음 또는 기존 음성 파일", buttons=["download"])
                record_submit = gr.Button("WAV 저장 및 회의록 작성", variant="primary")
                saved_recording = gr.File(label="저장된 WAV 녹음 파일 (다운로드)", interactive=False)
                record_status = gr.Markdown("마이크로 녹음하거나 기존 녹음 파일을 올린 후 버튼을 누르세요.")
            transcript = gr.Textbox(label="발언 기록 (수정 가능)", lines=12)
        with gr.Column():
            make = gr.Button("회의록 작성 / 갱신", variant="primary")
            gr.Markdown("### 회의 요약")
            summary = gr.Markdown("작성된 회의 요약이 여기에 표시됩니다.", buttons=["copy"])
            gr.Markdown("### 결정 사항")
            decisions = gr.Markdown("회의에서 확정된 결정 사항이 여기에 표시됩니다.", buttons=["copy"])
            gr.Markdown("### 할 일")
            todos = gr.Dataframe(value=[], headers=["할 일", "담당자", "기한"], datatype=["str", "str", "str"],
                                 column_count=3, interactive=False, wrap=True, buttons=["copy", "fullscreen"], show_label=False)
            with gr.Accordion("주요 논의 및 확인 사항", open=False):
                extra = gr.Markdown(buttons=["copy"])

    state = gr.State(initial_recording())
    minutes_outputs = [summary, decisions, todos, extra]
    record_submit.click(process_recording, [recording, material],
                        [saved_recording, transcript, *minutes_outputs, record_status],
                        api_name="process_recording", concurrency_id="meeting_audio")
    attach.click(import_files, [files, material], [material, file_status], api_name="import_meeting_files")
    make.click(write_minutes, [material, transcript], minutes_outputs, api_name="write_minutes")
    mic.start_recording(begin_recording, transcript, [state, status], concurrency_id="meeting_audio")
    mic.stream(stream_audio, [mic, state, material, automatic], [state, transcript, *minutes_outputs, status],
               stream_every=5, time_limit=3600, concurrency_id="meeting_audio", show_progress="hidden")
    mic.stop_recording(finish_recording, [state, material, automatic], [state, transcript, *minutes_outputs, status],
                       concurrency_id="meeting_audio")
