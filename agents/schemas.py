"""The exact structure each agent must return."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from tools.text import clean_text

# LLM answers are based on untrusted text, so they are cleaned before anyone sees them.
ShortText = Annotated[str, Field(max_length=120), AfterValidator(clean_text), Field(min_length=3)]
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


class SentimentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    positive: LongText
    negative: LongText
    doubts: LongText


AgentName = Literal["technical", "fundamentals", "risk", "news", "sentiment"]


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: LongText
    agents: list[AgentName] = Field(min_length=2, description="The agents whose facts support this point")


class ManagerOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: LongText
    agreements: list[Point] = Field(max_length=3)
    disagreements: list[Point] = Field(max_length=3)
