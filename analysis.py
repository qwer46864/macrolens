# analysis.py
import openai
import config
from signals.base import SignalResult

_STATUS_TEXT = {-1: "无数据", 0: "正常", 1: "警告", 2: "危险"}

_CLIENT: openai.OpenAI | None = None


def _client() -> openai.OpenAI:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = openai.OpenAI(api_key=config.OPENAI_API_KEY)
    return _CLIENT


def generate_analysis(results: dict[str, SignalResult], prob: float) -> str:
    if not config.OPENAI_API_KEY:
        return "（未配置 OPENAI_API_KEY，跳过 AI 分析）"

    lines = [f"衰退概率综合评分：{prob:.0f}%\n", "各指标当前状态："]
    for key, r in results.items():
        status_str = _STATUS_TEXT.get(r.status, "未知")
        lines.append(f"- {r.label}（{status_str}）：{r.description}")

    data_summary = "\n".join(lines)

    prompt = f"""你是一位宏观经济分析师，正在查看以下美国经济衰退监控仪表盘数据：

{data_summary}

请用中文，用 300 字左右，分析：
1. 当前经济形势总体判断
2. 主要积极因素和潜在风险点
3. 近期最需要关注的 1~2 个指标及理由

语言简洁专业，避免废话。"""

    response = _client().chat.completions.create(
        model="gpt-4o",
        max_tokens=600,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content
