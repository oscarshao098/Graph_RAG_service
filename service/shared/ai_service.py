from django.conf import settings
# from openai import AzureOpenAI
import json


# def get_azure_client() -> AzureOpenAI:
#     return AzureOpenAI(
#         api_key=settings.AZURE_OPENAI_API_KEY,
#         api_version=settings.AZURE_OPENAI_API_VERSION,
#         azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
#     )


def _extract_json_text(content: str) -> str:
    """
    嘗試從模型回覆中抽出 JSON 字串。
    處理 ```json ... ``` 或多餘文字的情況。
    """
    content = (content or "").strip()

    if content.startswith("```"):
        lines = content.splitlines()

        # 去掉第一行 ```json / ```
        if lines and lines[0].startswith("```"):
            lines = lines[1:]

        # 去掉最後一行 ```
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        content = "\n".join(lines).strip()

    start = content.find("{")
    end = content.rfind("}")

    if start != -1 and end != -1 and end > start:
        return content[start:end + 1]

    return content


def _normalize_keywords(value) -> list[str]:
    if not value:
        return []

    if isinstance(value, str):
        value = [value]

    if not isinstance(value, list):
        return []

    cleaned = []
    seen = set()

    for item in value:
        if not isinstance(item, str):
            continue

        kw = item.strip()
        if not kw:
            continue

        if kw not in seen:
            cleaned.append(kw)
            seen.add(kw)

    return cleaned[:8]


def analyze_text_with_azure(text: str) -> dict:
    text = (text or "").strip()

    if not text:
        return {
            "summary": "",
            "keywords": [],
            "model": settings.AZURE_OPENAI_CHAT_DEPLOYMENT,
        }

    client = get_azure_client()

    prompt = f"""
請分析以下文件內容，並只輸出 JSON。

要求：
1. summary：用繁體中文寫 2~4 句簡潔摘要
2. keywords：輸出 3~8 個關鍵字
3. 不要輸出 markdown
4. 不要輸出額外說明
5. JSON 格式只能是：

{{
  "summary": "...",
  "keywords": ["...", "..."]
}}

文件內容：
{text[:12000]}
"""

    try:
        response = client.chat.completions.create(
            model=settings.AZURE_OPENAI_CHAT_DEPLOYMENT,
            messages=[
                {
                    "role": "system",
                    "content": "你是文件分析助手。你只能輸出合法 JSON，不能輸出任何額外文字。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )

        content = response.choices[0].message.content or ""
        json_text = _extract_json_text(content)
        parsed = json.loads(json_text)

        summary = parsed.get("summary", "")
        if not isinstance(summary, str):
            summary = str(summary)

        summary = summary.strip()
        keywords = _normalize_keywords(parsed.get("keywords"))

        return {
            "summary": summary,
            "keywords": keywords,
            "model": settings.AZURE_OPENAI_CHAT_DEPLOYMENT,
        }

    except Exception as e:
        # 先保底，避免整個 task 因單頁失敗而中斷
        return {
            "summary": text[:200],
            "keywords": [],
            "model": settings.AZURE_OPENAI_CHAT_DEPLOYMENT,
            "error": str(e),
        }