from agent import BASE_URL, MODEL, client

print("Model:", MODEL, "| Base URL:", BASE_URL)
try:
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": "Reply with OK"}])
    print("SUCCESS:", r.choices[0].message.content)
except Exception as e:
    print("FAILED:", type(e).__name__, "-", e)