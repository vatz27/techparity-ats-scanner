from fastapi import APIRouter, Depends

from app import help as kb
from app.limits import limit_help
from app.schemas import HelpAnswer, HelpIn, HelpOut

router = APIRouter(prefix="/api/help", tags=["help"])


def _out(entry: kb.Entry) -> HelpAnswer:
    return HelpAnswer(title=entry.title, answer=entry.answer, link=entry.link, link_label=entry.link_label)


@router.post("/ask", response_model=HelpOut, dependencies=[Depends(limit_help)])
def ask(body: HelpIn) -> HelpOut:
    """The help chatbot. Public (it answers questions before sign-up too), local and free; limited per IP."""
    best, related, confident = kb.ask(body.question)
    return HelpOut(answer=_out(best) if best else None, related=[_out(e) for e in related], confident=confident)
