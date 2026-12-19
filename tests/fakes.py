from crewai import BaseLLM
from pydantic import PrivateAttr


class FakeLLM(BaseLLM):
    """Gives prepared answers, so tests are free and need no internet. It also saves every prompt."""

    _answers: list = PrivateAttr()
    _prompts: list = PrivateAttr(default_factory=list)

    def __init__(self, *answers):
        super().__init__(model="fake")
        self._answers = list(answers)

    @property
    def prompts(self):
        return self._prompts

    def call(self, messages, *args, **kwargs):
        self._prompts.append("\n".join(message["content"] for message in messages))
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
