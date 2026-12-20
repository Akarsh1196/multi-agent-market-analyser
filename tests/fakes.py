from crewai import BaseLLM
from pydantic import PrivateAttr


class FakeLLM(BaseLLM):
    """Gives prepared answers, so tests are free and need no internet. It also saves every prompt."""

    _answers: list = PrivateAttr()
    _prompts: list = PrivateAttr(default_factory=list)
    _on_request: object = PrivateAttr(default=None)

    def __init__(self, *answers):
        super().__init__(model="fake")
        self._answers = list(answers)

    @property
    def prompts(self):
        return self._prompts

    def with_hooks(self, on_request=None, on_answer=None):
        """Use this as make_llm. Requests are then counted, as with the real LLM."""
        self._on_request = on_request
        return self

    def call(self, messages, *args, **kwargs):
        if self._on_request:
            self._on_request()
        self._prompts.append("\n".join(message["content"] for message in messages))
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
