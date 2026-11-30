"""One-shot editor for audit finding group 'override must be a timed,
self-clearing permissive in series with the safety permits'.

Run from the repository root; deletes itself is done outside (git clean).
"""
import sys

DECL_VALVE = """    tonOvrdDur : TON; // Override duration timer: bounds a granted override to tOvrdDur
    tOvrdDur : TIME := T#60S; // Maximum time a qualified override stays in force before it self-clears
    xOvrdGranted : BOOL; // TRUE while a qualified, still-in-time override is in force - a permissive only, never a permit
"""
DECL_VALVE_NO_TOVRD = """    tonOvrdDur : TON; // Override duration timer: bounds a granted override to tOvrdDur
    tOvrd : TIME := T#10S; // Continuous-true time the override request must be held before it is honoured
    tOvrdDur : TIME := T#60S; // Maximum time a qualified override stays in force before it self-clears
    xOvrdGranted : BOOL; // TRUE while a qualified, still-in-time override is in force - a permissive only, never a permit
"""
ANCHOR_TONDELOK = "    tonDelOK : TON;\n"


def load(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        text = handle.read()
    assert "\r\n" in text, path
    assert text.replace("\r\n", "").count("\n") == 0, path
    return text.replace("\r\n", "\n")


def save(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write("\ufeff" + text.replace("\n", "\r\n"))


def rep(path, text, old, new):
    count = text.count(old)
    if count != 1:
        raise SystemExit(
            "%s: expected exactly 1 match, found %d for anchor:\n%r" % (path, count, old)
        )
    return text.replace(old, new)


def edit(path, pairs):
    text = load(path)
    for old, new in pairs:
        text = rep(path, text, old, new)
    save(path, text)
    print("edited", path)


V = "L2SIVacuum/POUs/Functions/Valves/"
D = "L2SIVacuum/POUs/Functions/Deprecated/Valves/"
P = "L2SIVacuum/POUs/Functions/Pumps/"

# --------------------------------------------------------------------------
# FB_VRC / FB_VRC_NC_ClsLS share the same body (finding #1528 / #1530)
# --------------------------------------------------------------------------
VRC_INTERLOCK_OLD = """IF NOT iq_stValve.xOPN_OK and NOT tonOvrd.Q THEN
    iq_stValve.pv_xOPN_SW := FALSE;
    iq_stValve.eVGC_State := ERR_ExtFault;
END_IF
"""
VRC_INTERLOCK_NEW = """(* An unsatisfied open permit is always reported, whatever the override state: the
   override only preserves the operator's open request, it never hides a fault or
   keeps the actuator enabled against the permit.  The request itself is dropped
   when no qualified override is in force. *)
IF NOT iq_stValve.xOPN_OK THEN
    iq_stValve.eVGC_State := ERR_ExtFault;
    IF NOT tonOvrd.Q THEN
        iq_stValve.pv_xOPN_SW := FALSE;
    END_IF
END_IF
"""

VRC_OVRD_OLD = """//Override timer
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=tOvrd);

(* Here's where the valve opens *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW AND iq_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode);
"""
VRC_OVRD_NEW = """//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=tOvrd);
//Override duration timer - runs from the moment the override is qualified and clears the
//request unconditionally after tOvrdDur, whether or not the permit recovers
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.pv_xOvrdOpn THEN
    iq_stValve.pv_xOvrdOpn := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve opens *)
(* The override is a permissive in series with the open permit, never a parallel path
   to the solenoid: a tripped external interlock keeps the valve closed, so an override
   only affects the vacuum logic above and never EPS, MPS or PMPS. *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW OR xOvrdGranted) AND iq_stValve.xOPN_OK;
"""

LOG_TRIG_OLD = "tOverrideActivated(CLK:= (tonOvrd.Q AND i_xOverrideMode));\n"
LOG_TRIG_NEW = "tOverrideActivated(CLK:= xOvrdGranted);\n"

edit(V + "FB_VRC.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE + ANCHOR_TONDELOK),
    (VRC_INTERLOCK_OLD, VRC_INTERLOCK_NEW),
    (VRC_OVRD_OLD, VRC_OVRD_NEW),
    (LOG_TRIG_OLD, LOG_TRIG_NEW),
])

edit(V + "FB_VRC_NC_ClsLS.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE + ANCHOR_TONDELOK),
    (VRC_INTERLOCK_OLD, VRC_INTERLOCK_NEW),
    (VRC_OVRD_OLD, VRC_OVRD_NEW),
    (LOG_TRIG_OLD, LOG_TRIG_NEW),
])

# --------------------------------------------------------------------------
# FB_VRC_EBD (finding #1532) - same body, no release-on-override-mode line
# --------------------------------------------------------------------------
edit(V + "FB_VRC_EBD.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE + ANCHOR_TONDELOK),
    (VRC_INTERLOCK_OLD, VRC_INTERLOCK_NEW),
    ("""//Override timer
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=T#10S);

(* Here's where the valve opens *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW AND iq_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode);
""",
     """// Release the Force Open bit when the system override is false
IF NOT(i_xOverrideMode) THEN  iq_stValve.pv_xOvrdOpn :=FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=tOvrd);
//Override duration timer - runs from the moment the override is qualified and clears the
//request unconditionally after tOvrdDur, whether or not the permit recovers
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.pv_xOvrdOpn THEN
    iq_stValve.pv_xOvrdOpn := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve opens *)
(* The override is a permissive in series with the open permit, never a parallel path
   to the solenoid: a tripped external interlock keeps the valve closed, so an override
   only affects the vacuum logic above and never EPS, MPS or PMPS. *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW OR xOvrdGranted) AND iq_stValve.xOPN_OK;
"""),
    (LOG_TRIG_OLD, LOG_TRIG_NEW),
])

# --------------------------------------------------------------------------
# FB_VRC_DA (finding #1529) - active open and active close permits
# --------------------------------------------------------------------------
edit(V + "FB_VRC_DA.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE + ANCHOR_TONDELOK),
    ("""//Override timer
tonOvrd(IN:=(iq_stValve.pv_xOvrdOpn OR iq_stValve.pv_xOvrdCls), PT:=tOvrd);

(* Here's where the valve Actuates *)
(*Evaluate EPS interlocks and the override*)
iq_stValve.q_xCLS_DO  := (i_CLS_OK AND iq_stValve.pv_xCLS_SW AND NOT iq_stValve.pv_xOPN_SW) OR (tonOvrd.Q AND iq_stValve.pv_xOvrdCls AND i_xOverrideMode);
iq_stValve.q_xOPN_DO  := (i_OPN_OK AND iq_stValve.pv_xOPN_SW AND NOT iq_stValve.pv_xCLS_SW) OR (tonOvrd.Q AND iq_stValve.pv_xOvrdOpn AND i_xOverrideMode) ;
""",
     """//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=(iq_stValve.pv_xOvrdOpn OR iq_stValve.pv_xOvrdCls), PT:=tOvrd);
//Override duration timer - runs from the moment the override is qualified and clears the
//requests unconditionally after tOvrdDur, whether or not the interlocks recover
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND (iq_stValve.pv_xOvrdOpn OR iq_stValve.pv_xOvrdCls) THEN
    iq_stValve.pv_xOvrdOpn := FALSE;
    iq_stValve.pv_xOvrdCls := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve Actuates *)
(*Evaluate EPS interlocks and the override*)
(* The override is a permissive in series with the open/close permits, never a parallel
   path to the solenoid: a tripped EPS/external interlock keeps the valve in its safe
   position, so an override only re-qualifies the vacuum logic and never EPS/MPS/PMPS. *)
iq_stValve.q_xCLS_DO  := ((iq_stValve.pv_xCLS_SW AND NOT iq_stValve.pv_xOPN_SW) OR (xOvrdGranted AND iq_stValve.pv_xOvrdCls)) AND i_CLS_OK;
iq_stValve.q_xOPN_DO  := ((iq_stValve.pv_xOPN_SW AND NOT iq_stValve.pv_xCLS_SW) OR (xOvrdGranted AND iq_stValve.pv_xOvrdOpn)) AND i_OPN_OK;
"""),
    ("""IF NOT iq_stValve.xOPN_OK and NOT tonOvrd.Q THEN
    iq_stValve.pv_xOPN_SW := FALSE;
    iq_stValve.eVGC_State := ERR_ExtFault;
END_IF
""",
     """(* A lost permit is always reported; the override only preserves the request *)
IF NOT iq_stValve.xOPN_OK THEN
    iq_stValve.eVGC_State := ERR_ExtFault;
    IF NOT tonOvrd.Q THEN
        iq_stValve.pv_xOPN_SW := FALSE;
    END_IF
END_IF
"""),
    ("""IF NOT iq_stValve.xCLS_OK and NOT tonOvrd.Q THEN
    iq_stValve.pv_xCLS_SW := FALSE;
    iq_stValve.eVGC_State := ERR_ExtFault;
END_IF
""",
     """(* A lost permit is always reported; the override only preserves the request *)
IF NOT iq_stValve.xCLS_OK THEN
    iq_stValve.eVGC_State := ERR_ExtFault;
    IF NOT tonOvrd.Q THEN
        iq_stValve.pv_xCLS_SW := FALSE;
    END_IF
END_IF
"""),
    (LOG_TRIG_OLD, LOG_TRIG_NEW),
])

# --------------------------------------------------------------------------
# FB_VRC_OK_CLS (finding #726)
# --------------------------------------------------------------------------
edit(V + "FB_VRC_OK_CLS.TcPOU", [
    ("""tonDelOK : TON;
rtOK	:	R_TRIG;
""",
     """tonDelOK : TON;
rtOK	:	R_TRIG;
    tonOvrdDur : TON; // Override duration timer: bounds a granted override to tOvrdDur
    tOvrd : TIME := T#10S; // Continuous-true time the override request must be held before it is honoured
    tOvrdDur : TIME := T#60S; // Maximum time a qualified override stays in force before it self-clears
    xOvrdGranted : BOOL; // TRUE while a qualified, still-in-time override is in force - a permissive only, never a permit
"""),
    ("""//Override timer
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=T#10S);

(* Here's where the valve opens *)
iq_stValve.q_xOPN_DO := NOT iq_stValve.xCLS_OK OR ((iq_stValve.pv_xOPN_SW AND iq_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode));""",
     """// Release the Force Open bit when the system override is false
IF NOT (i_xOverrideMode) THEN iq_stValve.pv_xOvrdOpn := FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.pv_xOvrdOpn, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the permit recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.pv_xOvrdOpn THEN
    iq_stValve.pv_xOvrdOpn := FALSE;
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve opens *)
(* Closing stays permitted only while xCLS_OK is TRUE - that term is never overridden.
   The open request is kept in series with the open permit, so an override can never
   open the valve against the external interlock. *)
iq_stValve.q_xOPN_DO := NOT iq_stValve.xCLS_OK OR ((iq_stValve.pv_xOPN_SW OR xOvrdGranted) AND iq_stValve.xOPN_OK);"""),
])

# --------------------------------------------------------------------------
# FB_VFS (finding #1525) - fast shutter
# --------------------------------------------------------------------------
edit(V + "FB_VFS.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE + ANCHOR_TONDELOK),
    ("""IF ((i_xTrigger) OR NOT (i_xPress_OK) OR NOT (i_xExt_OK))  AND NOT(xVeto) AND NOT (tonOvrd.Q AND i_xOverrideMode) THEN""",
     """(* A trigger, a lost press-OK hardware signal or a lost external (MPS/PMPS) interlock always
   closes the shutter - the override is not allowed to mask any of them. *)
IF ((i_xTrigger) OR NOT (i_xPress_OK) OR NOT (i_xExt_OK))  AND NOT(xVeto) THEN"""),
    ("""ELSIF ((rtOPN_SW.Q) AND xOPN_OK AND NOT i_xOpnLS) OR (tonOvrd.Q AND i_xOverrideMode) THEN""",
     """ELSIF xOPN_OK AND (((rtOPN_SW.Q) AND NOT i_xOpnLS) OR xOvrdGranted) THEN"""),
    ("""//Override timer
tonOvrd(IN:=i_xOverrideOpen, PT:=tOvrd);
""",
     """//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=i_xOverrideOpen, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the permit recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND i_xOverrideOpen THEN
    i_xOverrideOpen := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
// Release the force open request when the system override is false
IF NOT (i_xOverrideMode) THEN i_xOverrideOpen := FALSE; END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;
"""),
])

# --------------------------------------------------------------------------
# FB_VVC (finding #1533) and FB_VCC (finding #1470)
# --------------------------------------------------------------------------
edit(V + "FB_VVC.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE_NO_TOVRD + ANCHOR_TONDELOK),
    ("""//Override timer
tonOvrd(IN:=iq_stValve.xOvrdOpn, PT:=T#10S);

(* Here's where the valve opens *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW AND iq_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode);
""",
     """//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.xOvrdOpn, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the interlock recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.xOvrdOpn THEN
    iq_stValve.xOvrdOpn := FALSE;
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve opens *)
(* The override is a permissive in series with the external interlock, never a parallel
   path to the solenoid, so a tripped interlock always de-energises the valve. *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW OR xOvrdGranted) AND iq_stValve.xOPN_OK;
"""),
])

edit(D + "FB_VCC.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE_NO_TOVRD + ANCHOR_TONDELOK),
    ("""//Override timer
tonOvrd(IN:=iq_stValve.xOvrdOpn, PT:=T#10S);

(* Here's where the valve opens *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW AND iq_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode);
""",
     """// Release the Force Open bit when the system override is false
IF NOT (i_xOverrideMode) THEN iq_stValve.xOvrdOpn := FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.xOvrdOpn, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the interlock recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.xOvrdOpn THEN
    iq_stValve.xOvrdOpn := FALSE;
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve opens *)
(* The override is a permissive in series with the external interlock, never a parallel
   path to the solenoid, so a tripped interlock always de-energises the valve. *)
iq_stValve.q_xOPN_DO := (iq_stValve.pv_xOPN_SW OR xOvrdGranted) AND iq_stValve.xOPN_OK;
"""),
])

# --------------------------------------------------------------------------
# FB_VCC_NO (finding #1473) - the close output, and i_xExtILK_OK now used
# --------------------------------------------------------------------------
edit(D + "FB_VCC_NO.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE_NO_TOVRD + ANCHOR_TONDELOK),
    ("""//Override timer
tonOvrd(IN:=iq_stValve.pv_xOvrdCls, PT:=T#10S);

(* Here's where the valve is closed *)
iq_stValve.xCLS_DO := (iq_stValve.pv_xCLS_SW AND iq_stValve.xCLS_OK) OR (tonOvrd.Q AND i_xOverrideMode);""",
     """// Release the Force Close bit when the system override is false
IF NOT (i_xOverrideMode) THEN iq_stValve.pv_xOvrdCls := FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=iq_stValve.pv_xOvrdCls, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the interlock recovers, so a stuck interlock can never leave the override latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stValve.pv_xOvrdCls THEN
    iq_stValve.pv_xOvrdCls := FALSE;
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;

(* Here's where the valve is closed *)
(* The close request is computed in series with the close permit and with the external
   interlock this block is given, so an override can never close the valve against a
   tripped interlock and i_xExtILK_OK is no longer dead. *)
iq_stValve.xCLS_DO := (iq_stValve.pv_xCLS_SW OR xOvrdGranted) AND iq_stValve.xCLS_OK AND i_xExtILK_OK;"""),
])

# --------------------------------------------------------------------------
# FB_Kashiyama_VRC (finding #1524)
# --------------------------------------------------------------------------
edit(V + "FB_Kashiyama_VRC.TcPOU", [
    (ANCHOR_TONDELOK, DECL_VALVE_NO_TOVRD + ANCHOR_TONDELOK),
    ("""//Override timer
tonOvrd(IN:=q_stValve.pv_xOvrdOpn, PT:=T#10S);
""",
     """// Release the Force Open bit when the system override is false
IF NOT (i_xOverrideMode) THEN q_stValve.pv_xOvrdOpn := FALSE; END_IF
//Override qualification timer - the request must be held for tOvrd before it may act
tonOvrd(IN:=q_stValve.pv_xOvrdOpn, PT:=tOvrd);
//Override duration timer - clears the request unconditionally after tOvrdDur, whether or
//not the pump/ready/pressure/external-interlock permit recovers, so it can never stay latched
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND q_stValve.pv_xOvrdOpn THEN
    q_stValve.pv_xOvrdOpn := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND i_xOverrideMode AND NOT tonOvrdDur.Q;
"""),
    ("""(* Here's where the valve opens *)
q_stValve.q_xOPN_DO := (q_stValve.pv_xOPN_SW AND q_stValve.xOPN_OK) OR (tonOvrd.Q AND i_xOverrideMode);""",
     """(* Here's where the valve opens *)
(* The override is a permissive in series with the composite xOPN_OK permit (pump running and
   ready, chamber pressure, external interlock), never a parallel path to the solenoid. *)
q_stValve.q_xOPN_DO := (q_stValve.pv_xOPN_SW OR xOvrdGranted) AND q_stValve.xOPN_OK;"""),
])

# --------------------------------------------------------------------------
# FB_PTM_Ebara (finding #1505)
# --------------------------------------------------------------------------
edit(P + "FB_PTM_Ebara.TcPOU", [
    ("""
    (*IO*)

END_VAR]]>""",
     """
    (* Manual override: a time-qualified, self-clearing permissive only *)
    tonOvrd      : TON;              // Override qualification timer
    tonOvrdDur   : TON;              // Override duration timer: bounds how long a request is honoured
    tOvrd        : TIME := T#10S;    // Continuous-true time the request must be held before it is honoured
    tOvrdDur     : TIME := T#60S;    // Maximum override duration before the request self-clears
    xOvrdGranted : BOOL;             // TRUE while a qualified, still-in-time override is in force

    (*IO*)

END_VAR]]>"""),
    ("""(* Basic pump supervisory section *)
    (* If override mode, ignore everything else *)
IF iq_stPTM.i_xOverride THEN
    IF TOF_START.Q THEN
    iq_stPTM.q_RunDO:=TRUE;
    ELSIF TOF_STOP.Q THEN
        iq_stPTM.q_RunDO:=FALSE;
    END_IF
    //Handle faults - the way the Ebara cable is done, xFault is normally closed
ELSIF iq_stPTM.i_xFault OR (iq_stPTM.q_RunDO AND NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    iq_stPTM.q_xProtection:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF TOF_START.Q AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
    iq_stPTM.q_xStart:=TOF_START.Q;
//One section for when pump is told to stop
ELSIF TOF_STOP.Q THEN
        iq_stPTM.q_RunDO:=FALSE;
END_IF
""",
     """(* Override handling *)
(* The override request is only a timed, self-clearing permissive.  It can no longer skip the
   fault / external-run-permit branch below, and it is dropped after tOvrdDur whether or not
   the fault or the permit recovers. *)
tonOvrd(IN:=iq_stPTM.i_xOverride, PT:=tOvrd);
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stPTM.i_xOverride THEN
    iq_stPTM.i_xOverride := FALSE;
END_IF
xOvrdGranted := tonOvrd.Q AND NOT tonOvrdDur.Q;

(* Basic pump supervisory section *)
(* A fault or the loss of the external run permit always de-energises the pump and is never
   masked by an override; a start (or a qualified override) is only honoured while there is
   no fault and the external run permit is satisfied. *)
IF iq_stPTM.i_xFault OR (iq_stPTM.q_RunDO AND NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    iq_stPTM.q_xProtection:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF (TOF_START.Q OR xOvrdGranted) AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
    iq_stPTM.q_xStart:=TOF_START.Q;
//One section for when pump is told to stop
ELSIF TOF_STOP.Q THEN
        iq_stPTM.q_RunDO:=FALSE;
END_IF
"""),
])

# --------------------------------------------------------------------------
# FB_PTM_Ebara_010M (finding #1521) and FB_PTM_Ebara_011M (finding #698)
# --------------------------------------------------------------------------
PTM_DECL = """
    (* Manual override: a time-qualified, self-clearing permissive only *)
    tonOvrd      : TON;              // Override qualification timer
    tonOvrdDur   : TON;              // Override duration timer: bounds how long a request is honoured
    tOvrd        : TIME := T#10S;    // Continuous-true time the request must be held before it is honoured
    tOvrdDur     : TIME := T#60S;    // Maximum override duration before the request self-clears
    xOvrdGranted : BOOL;             // TRUE while a qualified, still-in-time override is in force

    (*IO*)
"""

edit(P + "FB_PTM_Ebara_010M.TcPOU", [
    ("""
    (*IO*)
    (*inputs*)
""", PTM_DECL + """    (*inputs*)
"""),
    ("""(* Basic pump supervisory section *)
    (* If override mode, ignore everything else *)
IF iq_stPTM.i_xOverride THEN
    IF iq_stPTM.xRunSW THEN
        iq_stPTM.q_RunDO:=TRUE;
    ELSE
        iq_stPTM.q_RunDO:=FALSE;
    END_IF
    //Handle faults
ELSIF iq_stPTM.i_xFault OR ( NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    iq_stPTM.xRunSW:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF iq_stPTM.xRunSW AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
END_IF
""",
     """(* Override handling *)
(* The override request is only a timed, self-clearing permissive.  It can no longer skip the
   fault / external-run-permit branch below, and it is dropped after tOvrdDur whether or not
   the fault or the permit recovers. *)
tonOvrd(IN:=iq_stPTM.i_xOverride, PT:=tOvrd);
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stPTM.i_xOverride THEN
    iq_stPTM.i_xOverride := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND NOT tonOvrdDur.Q;

(* Basic pump supervisory section *)
(* A fault or the loss of the external run permit always de-energises the pump and is never
   masked by an override; a run request (or a qualified override) is only honoured while
   there is no fault and the external run permit is satisfied. *)
IF iq_stPTM.i_xFault OR ( NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    iq_stPTM.xRunSW:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF (iq_stPTM.xRunSW OR xOvrdGranted) AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
END_IF
"""),
])

edit(P + "FB_PTM_Ebara_011M.TcPOU", [
    ("""
    (*IO*)
    (*inputs*)
""", PTM_DECL + """    (*inputs*)
"""),
    ("""(* Basic pump supervisory section *)
    (* If override mode, ignore everything else *)
IF iq_stPTM.i_xOverride THEN
    IF iq_stPTM.xRunSW THEN
        iq_stPTM.q_RunDO:=TRUE;
    ELSE
        iq_stPTM.q_RunDO:=FALSE;
    END_IF
    //Handle faults - the way the Ebara cable is done, xFault is normally closed
ELSIF iq_stPTM.i_xFault OR (iq_stPTM.q_RunDO AND NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    //iq_stPTM.q_xProtection:=FALSE;
    iq_stPTM.xRunSW:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF iq_stPTM.xRunSW AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
END_IF
""",
     """(* Override handling *)
(* The override request is only a timed, self-clearing permissive.  It can no longer skip the
   fault / external-run-permit branch below, and it is dropped after tOvrdDur whether or not
   the fault or the permit recovers. *)
tonOvrd(IN:=iq_stPTM.i_xOverride, PT:=tOvrd);
tonOvrdDur(IN:=tonOvrd.Q, PT:=tOvrdDur);
IF tonOvrdDur.Q AND iq_stPTM.i_xOverride THEN
    iq_stPTM.i_xOverride := FALSE;
    fbLogger(sMsg:='Override cleared after its configured duration', eSevr:=TcEventSeverity.Warning);
END_IF
xOvrdGranted := tonOvrd.Q AND NOT tonOvrdDur.Q;

(* Basic pump supervisory section *)
(* A fault or the loss of the external run permit always de-energises the pump and is never
   masked by an override; a run request (or a qualified override) is only honoured while
   there is no fault and the external run permit is satisfied. *)
IF iq_stPTM.i_xFault OR (iq_stPTM.q_RunDO AND NOT iq_stPTM.xExtRunOk) THEN
    iq_stPTM.q_RunDO:=FALSE;
    //iq_stPTM.q_xProtection:=FALSE;
    iq_stPTM.xRunSW:=FALSE;
    //And one for when we need to start the pump normally. Only allows pump to be started if ILK ok.
ELSIF (iq_stPTM.xRunSW OR xOvrdGranted) AND iq_stPTM.xExtRunOk THEN
    iq_stPTM.q_RunDO:=TRUE;
END_IF
"""),
])

# --------------------------------------------------------------------------
# FB_PIP_SIP (finding #1511) and FB_PIP_Gamma (finding #1508)
# --------------------------------------------------------------------------
PIP_ENABLE_OLD = """(* Enable HV *)
IF i_stGauge.rPRESS <= stPump.rHVEna_SP AND i_stGauge.xPRESS_OK THEN
    IF (stPump.xAutoOn) AND NOT (stPump.q_xHVEna_DO) THEN  stPump.q_xHVEna_DO := TRUE;
    ELSE stPump.q_xHVEna_DO := stPump.xHVEna_SW OR ((tonOvrd.Q AND i_xOverrideMode));
    END_IF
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
    IF (stPump.xAutoOn) AND NOT (stPump.q_xHVEna_DO) THEN  stPump.q_xHVEna_DO := TRUE;
    ELSE stPump.q_xHVEna_DO := stPump.xHVEna_SW;
    END_IF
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

for name in ("FB_PIP_SIP.TcPOU", "FB_PIP_Gamma.TcPOU"):
    edit(P + name, [
        (ANCHOR_TONDELOK, """    tonOvrdDur : TON; // Override duration timer: bounds a granted override to tOvrdDur
    tOvrdDur : TIME := T#60S; // Maximum time an override request stays in force before it self-clears
""" + ANCHOR_TONDELOK),
        (PIP_ENABLE_OLD, PIP_ENABLE_NEW),
        (PIP_ILK_OVRD_OLD, PIP_ILK_OVRD_NEW),
        (PIP_LOG_OLD, PIP_LOG_NEW),
    ])

print("all edits applied")
