"""The exact structure each agent must return."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from tools.text import clean_text

# LLM answers are based on untrusted text, so they are cleaned before anyone sees them.
ShortText = Annotated[str, Field(max_length=120), AfterValidator(clean_text), Field(min_length=3)]
Name = Annotated[str, Field(max_length=80), AfterValidator(clean_text), Field(min_length=1)]
LongText = Annotated[
    str, Field(max_length=800), AfterValidator(lambda text: clean_text(text, max_length=800)), Field(min_length=10)
]


class Theme(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ShortText
    explanation: LongText
    headline_numbers: list[int] = Field(min_length=1, description="Numbers of the headlines that support this theme")


class NewsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    themes: list[Theme] = Field(min_length=1, max_length=5)


class TechnicalOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    trend: LongText
    momentum: LongText
    levels: LongText


class RiskOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    volatility: LongText
    drawdown: LongText
    beta: LongText


class FundamentalsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    valuation: LongText
    growth: LongText
    debt: LongText
    margins: LongText


class Subject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline_number: int
    company: Name


class SentimentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The first field, so the LLM decides this before it writes. Only for our check, so it is left out of the result.
    subjects: list[Subject] = Field(max_length=30, exclude=True, description=(
        "For every headline labelled positive or negative: the company that this good or bad news is about"))

    overview: LongText
    positive: LongText
    negative: LongText
    doubts: LongText


class ManagerOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    agreement: LongText
    disagreement: LongText
    risk: LongText


class Argument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: LongText
    facts: list[int] = Field(min_length=1, max_length=3, description="Numbers of the facts that this claim uses")


class AdvocateOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arguments: list[Argument] = Field(min_length=2, max_length=3)
    weak_spot: Argument


class VerdictOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The two points come first, so the LLM looks at both sides before it decides.
    bull_point: LongText
    bear_point: LongText
    stronger: Literal["bull", "bear", "even"]
    reason: LongText
    unknown: LongText
