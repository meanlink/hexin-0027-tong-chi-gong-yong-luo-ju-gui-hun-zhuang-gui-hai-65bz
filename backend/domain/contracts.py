from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Code = Annotated[str, Field(min_length=2, max_length=32, pattern=r"^[A-Z0-9]+(?:-[A-Z0-9]+)*$")]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Micrometres = Annotated[int, Field(ge=200, le=5000)]
LoanState = Literal["out", "receiving", "waiting_model", "needs_calibration", "sorted", "stocked"]


class CaseIn(BaseModel):
    code: Code
    label: Note
    inspection_note: Note


class SlotIn(BaseModel):
    slot_code: Code
    engraved_stamp: Code
    pitch_um: Micrometres


class ReferenceIn(BaseModel):
    coupon: Code
    reading_um: Micrometres


class LoanIn(BaseModel):
    case_code: Code
    worksheet: Code
    borrower: Note


class BagIn(BaseModel):
    bag_seal: Code


class PieceIn(BaseModel):
    piece_tag: Code
    intake_stamp: Code | None = None
    readings_um: list[Micrometres] = Field(min_length=3, max_length=7)
    # 下一班等着领用的齿片置 true，复量台位裁决时优先安排本班。
    urgent: bool = False


class BenchShiftIn(BaseModel):
    shift_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)] | None = None


class WitnessIn(BaseModel):
    observed_stamp: Code
    inspection_note: Note


class ConfirmationIn(BaseModel):
    observed_stamp: Code
