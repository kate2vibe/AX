"""AI 학습 도우미의 기본 화면."""
import json

import gradio as gr
from llm import ask_role
from meeting import meeting_panel


TITLE = "AI 회의록 비서"
ROLE = """너는 처음 공부하는 학생을 위한 친절한 선생님이야.
강의 내용이나 질문을 쉬운 한국어로 설명해. 전문 용어에는 쉬운 예시를 들어 주고,
입력에 없는 사실은 보충 설명임을 표시해. 내용을 지어내지 마.
다음 JSON 형식으로만 답해. 퀴즈는 정확히 3문항으로 만들어.
{
  "explanation": "초보자를 위한 설명과 쉬운 예시",
  "summary": ["핵심 내용 1", "핵심 내용 2", "핵심 내용 3"],
  "terms": [{"term": "용어", "meaning": "쉬운 뜻"}],
  "quiz": [{"question": "질문", "answer": "정답", "reason": "해설"}]
}
요약과 용어는 입력 내용에 맞춰 간결하게 작성해."""

EXAMPLE = "LLM은 거대 언어 모델이며, API를 통해 내 프로그램과 연결할 수 있다. API 키는 서버를 사용할 수 있는 인증 수단이다."


def analyze(lecture):
    if not lecture.strip():
        return "강의 내용 또는 질문을 입력해 주세요.", "", []

    # 학교 LLM 서버에 설명, 요약, 퀴즈를 한 번에 요청한다.
    try:
        answer = ask_role(ROLE, lecture)
    except Exception:
        return "AI 답변을 받지 못했습니다. 서버 연결을 확인한 후 다시 시도해 주세요.", "", []

    try:
        first = answer.index("{")
        last = answer.rindex("}") + 1
        data = json.loads(answer[first:last])
        explanation = data["explanation"]
        summary = data["summary"]
        terms = data["terms"]
        quiz = data["quiz"]
        if not isinstance(explanation, str) or not isinstance(summary, list):
            raise ValueError("Invalid explanation or summary")
        if not isinstance(terms, list) or not isinstance(quiz, list):
            raise ValueError("Invalid terms or quiz")
        summary_text = "### 핵심 요약\n" + "\n".join(f"- {item}" for item in summary)
        summary_text += "\n\n### 주요 용어\n"
        summary_text += "\n".join(f"- **{item['term']}** — {item['meaning']}" for item in terms)
        cards = [(str(item["question"]), str(item["answer"]), str(item["reason"])) for item in quiz[:3]]
        return explanation, summary_text, cards
    except (ValueError, TypeError, KeyError, AttributeError):
        # 형식이 깨진 경우에도 원래 AI 답변을 읽을 수 있게 한다.
        return (answer or "AI가 빈 답변을 반환했습니다."), "", []


def basic_results(lecture):
    explanation, summary, cards = analyze(lecture)
    quiz = "\n\n".join(
        f"**{index}. {question}**\n\n정답 — {answer}\n\n해설 — {reason}"
        for index, (question, answer, reason) in enumerate(cards, 1)
    )
    return explanation, summary, quiz


def build_app():
    with gr.Blocks(title=TITLE, analytics_enabled=False) as app:
        gr.Markdown(f"# {TITLE}\n강의 내용을 이해하고, 핵심을 정리하고, 퀴즈로 복습해 보세요.")
        with gr.Accordion("회의 파일 첨부 및 실시간 회의 기록", open=True):
            meeting_panel()
        gr.Markdown("## 학습 도우미")
        with gr.Row():
            with gr.Column(scale=1):
                lecture = gr.Textbox(label="강의 내용 또는 질문", lines=13,
                                     placeholder="이해하기 어려운 강의 자료나 개념을 입력하세요.")
                with gr.Row():
                    analyze_button = gr.Button("분석하기", variant="primary")
                    example_button = gr.Button("예시 입력")
                    clear_button = gr.Button("초기화")
            with gr.Column(scale=1):
                gr.Markdown("### 쉬운 설명")
                explanation = gr.Markdown("강의 내용을 입력하고 분석하기를 누르세요.", container=True)
                gr.Markdown("### 핵심 요약 및 용어")
                summary = gr.Markdown(container=True)
                gr.Markdown("### 복습 퀴즈")
                quiz = gr.Markdown(container=True)

        analyze_button.click(basic_results, lecture, [explanation, summary, quiz], api_name="analyze")
        example_button.click(lambda: EXAMPLE, outputs=lecture)
        clear_button.click(lambda: ("", "", "", ""), outputs=[lecture, explanation, summary, quiz])
    return app


if __name__ == "__main__":
    build_app().launch(inbrowser=True, server_name="127.0.0.1", server_port=7860, share=False,
                       theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate"))
