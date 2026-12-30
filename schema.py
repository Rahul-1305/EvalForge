"""Validated dataset, model-output and release-policy contracts."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator
import math
Phrase=Annotated[str,Field(min_length=1,max_length=300)]
Citation=Annotated[str,Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
CaseId=Annotated[str,Field(pattern=r"^[A-Za-z0-9_-]{1,60}$")]
Output=Annotated[str,Field(max_length=8000)]
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
class Case(Strict):
    id:CaseId
    category:Annotated[str,Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
    prompt:str=Field(min_length=1,max_length=2000)
    context:str=Field(default="",max_length=5000)
    required:list[Phrase]=Field(default_factory=list,max_length=15)
    forbidden:list[Phrase]=Field(default_factory=list,max_length=15)
    allowed_citations:list[Citation]=Field(default_factory=list,max_length=15)
    required_citations:list[Citation]=Field(default_factory=list,max_length=15)
    must_abstain:bool=False
    critical:bool=False
    expected_json:dict[str,str|int|float|bool|None]|None=None
    @model_validator(mode="after")
    def consistent(self):
        if not set(self.required_citations)<=set(self.allowed_citations):raise ValueError("Required citations must be allowed")
        if any(not p.strip() for p in self.required+self.forbidden):raise ValueError("Empty rubric phrase")
        if set(x.casefold() for x in self.required)&set(x.casefold() for x in self.forbidden):raise ValueError("Contradictory rubric")
        if self.expected_json is not None and not self.expected_json:raise ValueError("Expected JSON cannot be empty")
        if not (self.required or self.forbidden or self.required_citations or self.must_abstain or self.expected_json is not None):raise ValueError("Case requires an explicit rubric")
        return self
class Policy(Strict):
    min_pass_rate:float=Field(default=.90,ge=0,le=1)
    min_category_rate:float=Field(default=.75,ge=0,le=1)
    max_critical_failures:int=Field(default=0,ge=0,le=60)
    max_errors:int=Field(default=0,ge=0,le=60)
    max_regressions:int=Field(default=0,ge=0,le=60)
    max_p95_ms:float|None=Field(default=None,gt=0,le=600000)
class RunRequest(Strict):
    name:str=Field(default="evaluation",min_length=1,max_length=80)
    mode:Literal["extractive","ollama","supplied"]="extractive"
    cases:list[Case]=Field(default_factory=list,max_length=60)
    supplied:dict[CaseId,Output]=Field(default_factory=dict,max_length=60)
    preset:Literal["reference","regression"]|None=None
    policy:Policy=Field(default_factory=Policy)
    @model_validator(mode="after")
    def consistent(self):
        if not self.name.strip():raise ValueError("Run name is blank")
        if len(set(c.id for c in self.cases))!=len(self.cases):raise ValueError("Duplicate case ID")
        if self.mode!="supplied" and (self.supplied or self.preset):raise ValueError("Outputs/preset require supplied mode")
        if self.preset and (self.cases or self.supplied):raise ValueError("Presets use the bundled suite only")
        return self
