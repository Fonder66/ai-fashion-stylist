import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from threading import local

from PIL import Image

CASES = (
    ("01", "skirt.png", "Серая короткая теннисная юбка со складками",
     "Такая же серая короткая теннисная юбка со складками"),
    ("02", "leggings.png", "Леггинсы с леопардовым принтом",
     "Найди похожие леггинсы с таким же леопардовым принтом"),
    ("03", "sneakers.png", "Белые кроссовки на массивной подошве",
     "Такие же белые кроссовки на массивной подошве"),
    ("04", "sneakers.png", "Чёрные кроссовки на массивной подошве",
     "Такие же кроссовки на массивной подошве, но чёрные"),
)
MODES = ("text", "photo", "combined")


def run(notebook, image_dir, output, workers):
    document = json.loads(notebook.read_text(encoding="utf-8-sig"))
    namespace = {"__name__": "__main__"}
    for cell in document["cells"]:
        source = "".join(cell.get("source", []))
        if cell["cell_type"] == "code" and source.startswith(
            ("# 2.", "# 3.", "# 4.", "# 5.", "# 6.")
        ):
            exec(compile(source, str(notebook), "exec"), namespace)

    # Сохраняем карточки перед HTML-рендерингом, сохраняя исходный алгоритм поиска.
    current = local()
    def gallery(products, notes):
        current.products = [asdict(product) for product in products]
        current.notes = notes
        return ""

    def panel(attrs, query, card_count, has_photo):
        current.attrs = attrs
        current.query = query
        return ""

    namespace.update(gallery=gallery, stylist_panel=panel)

    def evaluate(job):
        (case, filename, text, wish), mode = job
        photo = None
        if mode != "text":
            with Image.open(image_dir / filename) as picture:
                photo = picture.copy()
        request = {"text": text, "photo": "", "combined": wish}[mode]
        namespace["find_outfit"](photo, request, "Везде", progress=lambda *args, **kwargs: None)
        return {
            "case": case, "mode": mode, "text": request, "query": current.query,
            "attrs": current.attrs, "cards": current.products, "notes": current.notes,
        }

    jobs = [(case, mode) for case in CASES for mode in MODES]
    with output.open("w", encoding="utf-8") as file, ThreadPoolExecutor(max_workers=workers) as pool:
        for record in pool.map(evaluate, jobs):
            print(record["case"], record["mode"], len(record["cards"]), flush=True)
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
            file.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сохранение выдачи для 12 запросов")
    parser.add_argument("--notebook", type=Path, default=Path("AI_Fashion_Stylist.ipynb"))
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("выдача.jsonl"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    run(args.notebook, args.images, args.output, args.workers)

