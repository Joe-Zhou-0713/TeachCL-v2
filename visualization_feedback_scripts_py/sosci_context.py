"""Read and validate the SoSci metadata passed to the chatbot URL."""

from dataclasses import asdict, dataclass
import re


ARM_LABELS = {"1": "CONTROL", "2": "VF", "3": "RP"}
PHASE_CODES = {
    "PRETEST1": "PR1",
    "PRETEST2": "PR2",
    "SESSION1": "S1",
    "SESSION2": "S2",
    "SESSION3": "S3",
    "POSTTEST1": "PO1",
    "POSTTEST2": "PO2",
}
_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9_-]+$")
_PARTICIPANT_CODE = re.compile(r"^P_[A-Za-z0-9_-]+$")


class SoSciContextError(ValueError):
    """Raised when SoSci metadata is present but incomplete or inconsistent."""


@dataclass(frozen=True)
class SoSciContext:
    participant_code: str
    arm_code: str
    group_label: str
    study_phase: str
    phase_code: str
    session_run_id: str
    scenario_id: str
    composite_serial: str
    filename_prefix: str

    def to_record(self):
        """Return JSON-ready metadata for the exported session record."""
        return asdict(self)


def _query_value(query_params, name):
    value = query_params.get(name)
    if isinstance(value, (list, tuple)):
        if len(value) != 1:
            raise SoSciContextError(f"Expected one value for '{name}'.")
        value = value[0]
    if value is None:
        return ""
    return str(value).strip()


def read_sosci_context(query_params):
    """Parse the URL parameters emitted by the SoSci task-page PHP code.

    Return ``None`` for a standalone launch with no SoSci metadata. If any
    SoSci metadata is present, require a complete, internally consistent set
    so a participant's transcript cannot be silently attributed to a wrong
    group or phase.
    """
    names = (
        "participant_code",
        "arm_code",
        "study_phase",
        "session_run_id",
        "scenario_id",
    )
    values = {name: _query_value(query_params, name) for name in names}
    if not any(values.values()):
        return None

    missing = [name for name, value in values.items() if not value]
    if missing:
        raise SoSciContextError(
            "SoSci link is missing required metadata: " + ", ".join(missing)
        )

    participant_code = values["participant_code"]
    arm_code = values["arm_code"]
    study_phase = values["study_phase"].upper()
    session_run_id = values["session_run_id"]
    scenario_id = values["scenario_id"]

    if not _PARTICIPANT_CODE.fullmatch(participant_code):
        raise SoSciContextError("The SoSci participant code has an invalid format.")
    if arm_code not in ARM_LABELS:
        raise SoSciContextError("The SoSci arm_code must be 1, 2, or 3.")
    if study_phase not in PHASE_CODES:
        raise SoSciContextError(f"Unsupported SoSci study phase: {study_phase}.")
    if not _SAFE_TOKEN.fullmatch(session_run_id):
        raise SoSciContextError("The SoSci session_run_id has an invalid format.")
    if not _SAFE_TOKEN.fullmatch(scenario_id):
        raise SoSciContextError("The SoSci scenario_id has an invalid format.")

    group_label = ARM_LABELS[arm_code]
    expected_run_id = f"{group_label}_{participant_code}_{study_phase}_RUN1"
    if session_run_id != expected_run_id:
        raise SoSciContextError(
            "The SoSci session_run_id does not match the participant, group, and phase."
        )

    phase_code = PHASE_CODES[study_phase]
    composite_serial = f"{participant_code}_C{arm_code}_{phase_code}"
    return SoSciContext(
        participant_code=participant_code,
        arm_code=arm_code,
        group_label=group_label,
        study_phase=study_phase,
        phase_code=phase_code,
        session_run_id=session_run_id,
        scenario_id=scenario_id,
        composite_serial=composite_serial,
        # Matches NX01_01 and retains the task run marker for file uniqueness.
        filename_prefix=f"{composite_serial}_RUN1",
    )
