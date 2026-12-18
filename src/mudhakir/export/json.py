from mudhakir.schemas import Study


def render(doc: Study) -> str:
    return doc.model_dump_json(indent=2) + "\n"
