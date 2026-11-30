"""Follow-up edit: FB_PIP_Gamma (finding #1508). Its HV-enable branch has no
inner auto-on IF, so the SIP anchor does not match."""

PIP_ENABLE_OLD = """(* Enable HV *)
IF i_stGauge.rPRESS <= stPump.rHVEna_SP AND i_stGauge.xPRESS_OK THEN
    stPump.q_xHVEna_DO := stPump.xHVEna_SW OR ((tonOvrd.Q AND i_xOverrideMode));
    stPump.xILKOk:= TRUE;
ELSIF stPump.q_xHVEna_DO (*AND timer.Q*) THEN
    IF q_IG.rPRESS > (stPump.rHVEna_SP + stPump.rHYS_PR) THEN // Ion pumps when running switches off based on their own pressure readings
        stPump.q_xHVEna_DO := FALSE;
        stPump.xHVEna_SW := FALSE;
        stPump.xILKOk := FALSE;
    ELSE
        stPump.q_xHVEna_DO := stPump.xHVEna_SW OR ((tonOvrd.Q AND i_xOverrideMode));
    END_IF
ELSIF (tonOvrd.Q AND i_xOverrideMode) THEN
    stPump.q_xHVEna_DO := TRUE;
ELSE
"""
PIP_ENABLE_NEW = """(* Enable HV *)
(* The HV enable is computed in series with the gauge pressure interlock and the gauge-OK
   signal.  The override is deliberately absent from this expression: it can never energise
   the ion pump against a bad vacuum, a missing gauge signal or a pump fault. *)
IF i_stGauge.rPRESS <= stPump.rHVEna_SP AND i_stGauge.xPRESS_OK THEN
    stPump.q_xHVEna_DO := stPump.xHVEna_SW;
    stPump.xILKOk:= TRUE;
ELSIF stPump.q_xHVEna_DO (*AND timer.Q*) THEN
    IF q_IG.rPRESS > (stPump.rHVEna_SP + stPump.rHYS_PR) THEN // Ion pumps when running switches off based on their own pressure readings
        stPump.q_xHVEna_DO := FALSE;
        stPump.xHVEna_SW := FALSE;
        stPump.xILKOk := FALSE;
    ELSE
        stPump.q_xHVEna_DO := stPump.xHVEna_SW;
    END_IF
ELSE
"""

PIP_ILK_OVRD_OLD = """// Release the Force DO bit when the system override is false
IF NOT(i_xOverrideMode) THEN stPump.pv_xOvrdStart :=FALSE; END_IF
//Override timer
tonOvrd(IN:= stPump.pv_xOvrdStart, PT:=tOvrd);
"""
PIP_ILK_OVRD_NEW = """// Release the Force DO bit when the system override is false
IF NOT(i_xOverrideMode) THEN stPump.pv_xOvrdStart :=FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it is honoured
tonOvrd(IN:= stPump.pv_xOvrdStart, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or not
//the interlock recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:= tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND stPump.pv_xOvrdStart THEN
    stPump.pv_xOvrdStart := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
"""

PIP_LOG_OLD = "IF tOverrideActivated.Q THEN fbLogger(sMsg:='Pump override mode activated', eSevr:=TcEventSeverity.Warning); END_IF\n"
PIP_LOG_NEW = "IF tOverrideActivated.Q THEN fbLogger(sMsg:='Pump override requested - HV enable remains controlled by the pressure interlock', eSevr:=TcEventSeverity.Warning); END_IF\n"

DECL_OLD = "    tonDelOK : TON;\n"
DECL_NEW = """    tonOvrdDur : TON; // Override duration timer: bounds a granted override to tOvrdDur
    tOvrdDur : TIME := T#60S; // Maximum time an override request stays in force before it self-clears
    tonDelOK : TON;
"""

path = "L2SIVacuum/POUs/Functions/Pumps/FB_PIP_Gamma.TcPOU"
with open(path, "r", encoding="utf-8-sig", newline="") as handle:
    text = handle.read()
assert "\r\n" in text
text = text.replace("\r\n", "\n")

for old, new in (
    (DECL_OLD, DECL_NEW),
    (PIP_ENABLE_OLD, PIP_ENABLE_NEW),
    (PIP_ILK_OVRD_OLD, PIP_ILK_OVRD_NEW),
    (PIP_LOG_OLD, PIP_LOG_NEW),
):
    count = text.count(old)
    if count != 1:
        raise SystemExit("expected 1 match, found %d for:\n%r" % (count, old))
    text = text.replace(old, new)

with open(path, "w", encoding="utf-8", newline="") as handle:
    handle.write("\ufeff" + text.replace("\n", "\r\n"))
print("edited", path)
