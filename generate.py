"""Generate a static event feed outside the game. Python 3, standard library."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import urllib.request
import urllib.error

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
TOPICS = ("fuel", "demand", "fees", "tourism", "staff", "competition")
PROMPT = """Придумай для симулятора авиакомпании по два разных вымышленных события на русском по каждой теме.
fuel — рост цены керосина, demand — снижение спроса, fees — рост аэропортовых сборов,
tourism — рост спроса у туристов, staff — нехватка персонала, competition — скидки конкурента.
Верни только JSON-объект с шестью указанными английскими ключами. Значение каждого — массив из двух объектов.
Пиши простыми законченными предложениями. Проверь согласование слов. Избегай канцелярита.
Пример объекта {"story":"Ремонт трубопровода задержал доставку топлива в аэропорт.","amount":17}.
story — объясни причину одной фразой до 120 знаков без цифр, реальных брендов, имён, советов и ссылок.
amount — величина изменения в процентах, целое от 12 до 25."""


def validate(data):
    result = {}
    for topic in TOPICS:
        rows = []
        for obj in data[topic][:3]:
            if not isinstance(obj, dict) or not isinstance(obj.get("story"), str):
                continue
            story, n = obj["story"].strip(), obj.get("amount")
            if not (12 <= len(story) <= 160 and story.isprintable()
                    and type(n) is int and 12 <= n <= 25
                    and "://" not in story and not any(c.isdigit() for c in story)):
                continue
            rows.append(dict(story=story, amount=n))
        if not rows:
            raise ValueError("Missing events")
        result[topic] = rows
    return result


def generate(key, dest):
    models = ["nvidia/nemotron-3.5-lightning-30b-a3b", "qwen/qwen4-35b-a3b", "nvidia/nemotron-3.5-bolt-e4b"]
    if os.getenv("NVIDIA_MODEL"):
        models = [os.environ["NVIDIA_MODEL"]]
    for model in models:
        print("Requesting", model, flush=True)
        payload = dict(model=model, messages=[dict(role="user", content=PROMPT)],
                       temperature=.6, max_tokens=2800, stream=False,
                       chat_template_kwargs={"enable_thinking":False})
        req = urllib.request.Request(URL, json.dumps(payload).encode(),
                                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=155) as response:
                msg = json.loads(response.read(262144))["choices"][0]
                text = msg["message"]["content"] or ""
                print("Result length", len(text), "truncated", msg.get("finish_reason")=="length")
            break
        except urllib.error.HTTPError as err:
            print("HTTP status",err.code)
            if err.code != 404 or model == models[-1]:
                raise
    feed = validate(json.loads(text[text.index("{"):text.rindex("}")+1]))
    if key in json.dumps(feed, ensure_ascii=False):
        raise ValueError("Unexpected response")
    with tempfile.NamedTemporaryFile("w", dir=dest.parent, encoding="utf8", delete=False) as f:
        json.dump(feed, f, ensure_ascii=False)
    os.chmod(f.name, 0o644)
    os.replace(f.name, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--interval", type=int, default=0, help="refresh interval in seconds")
    args = parser.parse_args()
    key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not key or (args.interval and args.interval < 3600):
        parser.error("Set NVIDIA_API_KEY on the server. Minimum refresh interval is 3600 seconds.")
    while True:
        try:
            generate(key, args.output)
        except Exception as err:
            print("Feed unchanged", type(err).__name__, getattr(err, "code", ""), file=sys.stderr)
            if not args.interval:
                sys.exit(1)
        if not args.interval:
            break
        time.sleep(args.interval)
