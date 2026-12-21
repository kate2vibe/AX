"""카드와 복습 탭을 사용하는 AI 학습 도우미 화면."""
import gradio as gr
from app import EXAMPLE, analyze
from meeting import meeting_panel


def card_results(lecture):
    explanation, summary, cards = analyze(lecture)
    questions = [f"**{index}. {question}**" for index, (question, _, _) in enumerate(cards, 1)]
    answers = [f"**정답** — {answer}\n\n**해설** — {reason}" for _, answer, reason in cards]
    questions += ["아직 생성된 문제가 없습니다."] * (3 - len(questions))
    answers += [""] * (3 - len(answers))
    result_status = f"복습 카드 {len(cards)}개가 준비되었어요." if cards else "강의 내용과 설명을 확인해 주세요."
    return explanation, summary, result_status, *questions, *answers


CSS = """
.gradio-container { max-width: 1160px !important; }
#intro { background: #203e3a; padding: 24px 30px; border-radius: 18px; margin-bottom: 15px; }
#intro h1, #intro p { color: #f6f8f3 !important; }
.lesson-panel { border: 1px solid var(--border-color-primary); border-radius: 14px; padding: 16px; }
.question-card { background: var(--background-fill-secondary); border-radius: 12px; padding: 16px; }
"""


def build_cards():
    with gr.Blocks(title="AI 학습 도우미 | 학습 카드", analytics_enabled=False) as app:
        gr.Markdown("# AI 학습 도우미\n오늘 배운 내용을 내 것으로 만들어 보세요.", elem_id="intro")
        with gr.Accordion("회의 파일 첨부 및 실시간 회의 기록", open=True):
            meeting_panel()
        gr.Markdown("## 학습 카드")
        with gr.Row():
            with gr.Column(scale=1, elem_classes="lesson-panel"):
                gr.Markdown("### 학습 자료")
                lecture = gr.Textbox(label="강의 내용 또는 질문", lines=12,
                                     placeholder="오늘 배운 내용이나 궁금한 개념을 붙여넣으세요.")
                analyze_button = gr.Button("학습 시작", variant="primary")
                with gr.Row():
                    example_button = gr.Button("예시 사용")
                    clear_button = gr.Button("초기화")
                status = gr.Markdown("자료를 입력하면 학습 콘텐츠가 생성됩니다.")
            with gr.Column(scale=2, elem_classes="lesson-panel"):
                with gr.Tabs():
                    with gr.Tab("쉬운 설명"):
                        explanation = gr.Markdown("먼저 왼쪽에 학습 자료를 입력해 주세요.")
                    with gr.Tab("핵심 노트"):
                        summary = gr.Markdown("핵심 내용과 주요 용어를 이곳에서 정리합니다.")
                    with gr.Tab("퀴즈 카드"):
                        gr.Markdown("정답을 떠올린 뒤 각 카드의 정답과 해설을 펼쳐보세요.")
                        questions = []
                        answers = []
                        for index in range(1, 4):
                            with gr.Group(elem_classes="question-card"):
                                questions.append(gr.Markdown(f"**문제 {index}**"))
                                with gr.Accordion("정답과 해설 보기", open=False):
                                    answers.append(gr.Markdown(""))

        outputs = [explanation, summary, status, *questions, *answers]
        analyze_button.click(card_results, lecture, outputs, api_name="study")
        example_button.click(lambda: EXAMPLE, outputs=lecture)
        clear_button.click(lambda: ("", "", "", "자료를 입력하면 학습 콘텐츠가 생성됩니다.",
                                    "**문제 1**", "**문제 2**", "**문제 3**", "", "", ""),
                           outputs=[lecture, *outputs])
    return app


if __name__ == "__main__":
    build_cards().launch(inbrowser=True, server_name="127.0.0.1", server_port=7861, share=False,
                         css=CSS, theme=gr.themes.Soft(primary_hue="teal", neutral_hue="slate"))
