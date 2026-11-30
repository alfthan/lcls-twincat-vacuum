#!/usr/bin/env python3
"""Apply the shared-logger edits to the three L2SIVacuum function blocks.

Files are CRLF encoded TwinCAT XML; edits are made on LF and converted back.
Every replacement asserts that it matched exactly once.
"""
import sys

KASHI = "L2SIVacuum/POUs/Functions/Pumps/FB_KashiyamaPump_G.TcPOU"
TD20 = "L2SIVacuum/POUs/Serial drivers/Pumps/Oerlikon TD20/FB_TD20SerialDriver.TcPOU"
PFEI = "L2SIVacuum/POUs/Serial drivers/Pumps/Pfeiffer/FB_PfeifferTransaction.TcPOU"


def load(path):
    with open(path, "rb") as fp:
        raw = fp.read().decode("utf-8")
    assert "\r\n" in raw
    assert raw.count("\n") == raw.count("\r\n"), "mixed line endings in " + path
    return raw.replace("\r\n", "\n")


def save(path, text):
    with open(path, "wb") as fp:
        fp.write(text.replace("\n", "\r\n").encode("utf-8"))


def sub(text, old, new, path):
    n = text.count(old)
    if n != 1:
        sys.exit("FAILED (%d matches) in %s:\n%r" % (n, path, old[:200]))
    return text.replace(old, new)


# ---------------------------------------------------------------- Kashiyama ---
t = load(KASHI)

t = sub(t, """(* This function block does basic controls FOR the Kashiyama pump. Turns off pump
in the event of errors/ warnings. Provides interlocking interface.*)
FUNCTION_BLOCK FB_KashiyamaPump_G""", """(* This function block does basic controls FOR the Kashiyama pump. Turns off pump
in the event of errors/ warnings. Provides interlocking interface.

    Usage: one instance per Kashiyama dry pump. Wire the AT%I*/AT%Q* IO, command
    the pump through M_Run / M_Reset / M_Remote and read status from q_stPump.

    Objectives: supervise the remote, run and low speed outputs against the pump
    alarm and running feedback, evaluate q_stPump.eState, and report every state
    transition and fault through the project's shared logger (FB_LogMessage) as a
    structured event, so diagnostics consumers no longer depend on a caller
    forwarding q_stPump.

    History: 2026-11-30 - added shared logger events for state transitions and
             faults. The q_* outputs are unchanged.
*)
FUNCTION_BLOCK FB_KashiyamaPump_G""", KASHI)

t = sub(t, """VAR
    TONtmr : TON;
    resetTmr : TON;

    (* Output *)""", """VAR
    TONtmr : TON;
    resetTmr : TON;

    (* Diagnostics: shared logger, structured event payload and state tracking *)
    fbLogger : FB_LogMessage := (eSubsystem:=E_SubSystem.VACUUM); // Project logger
    fbJson : FB_JsonSaxWriter; // Builds the JSON payload of each event
    ePrevState : E_PumpState; // Last logged pump state
    tAlarmLost : F_TRIG; // Pump alarm OK bit dropped
    sStateOld : STRING; // Previous state name for the event payload
    sStateNew : STRING; // New state name for the event payload
    eSevr : TcEventSeverity; // Severity of the event being emitted

    (* Output *)""", KASHI)

t = sub(t, """ELSE
    q_stPump.eState := pumpFAULT;
END_IF

//Mapping
M_IO();""", """ELSE
    q_stPump.eState := pumpFAULT;
END_IF

(*Diagnostics*)
ACT_Logger();

//Mapping
M_IO();""", KASHI)

t = sub(t, """    <Method Name="M_Alarm" Id="{7e55e378-9ab6-4983-add4-a4faf7232b2c}">""", """    <Action Name="ACT_Logger" Id="{15cac549-38ab-4cd3-af21-6c36712d196e}">
      <Implementation>
        <ST><![CDATA[(* Emit structured state transition and fault events through the shared logger *)
(*State transition event*)
IF q_stPump.eState <> ePrevState THEN
    CASE ePrevState OF
        pumpSTOPPED:
            sStateOld := 'STOPPED';
        pumpSTARTING:
            sStateOld := 'STARTING';
        pumpRUNNING:
            sStateOld := 'RUNNING';
        pumpSTOPPING:
            sStateOld := 'STOPPING';
        pumpFAULT:
            sStateOld := 'FAULT';
    ELSE
        sStateOld := 'UNKNOWN';
    END_CASE

    CASE q_stPump.eState OF
        pumpSTOPPED:
            sStateNew := 'STOPPED';
            eSevr := TcEventSeverity.Info;
        pumpSTARTING:
            sStateNew := 'STARTING';
            eSevr := TcEventSeverity.Info;
        pumpRUNNING:
            sStateNew := 'RUNNING';
            eSevr := TcEventSeverity.Info;
        pumpSTOPPING:
            sStateNew := 'STOPPING';
            eSevr := TcEventSeverity.Info;
        pumpFAULT:
            sStateNew := 'FAULT';
            eSevr := TcEventSeverity.Critical;
    ELSE
        sStateNew := 'UNKNOWN';
        eSevr := TcEventSeverity.Warning;
    END_CASE

    fbJson.StartObject();
    fbJson.AddKey('schema');
    fbJson.AddString('ST_KashiyamaDryPump.eState');
    fbJson.AddKey('device');
    fbJson.AddString('FB_KashiyamaPump_G');
    fbJson.AddKey('previous_state');
    fbJson.AddString(sStateOld);
    fbJson.AddKey('state');
    fbJson.AddString(sStateNew);
    fbJson.AddKey('ilk_ok');
    fbJson.AddBool(q_stPump.xIlkOK);
    fbJson.AddKey('alarm_ok');
    fbJson.AddBool(q_stPump.i_xAlarmOK);
    fbJson.AddKey('run_do');
    fbJson.AddBool(q_stPump.q_xRunDO);
    fbJson.AddKey('is_run');
    fbJson.AddBool(q_stPump.i_xIsRun);
    fbJson.CopyDocument(fbLogger.sJson, SIZEOF(fbLogger.sJson));
    fbLogger(sMsg:=CONCAT('Kashiyama dry pump state transition: ', sStateNew), eSevr:=eSevr);
    fbJson.ResetDocument();

    ePrevState := q_stPump.eState;
END_IF

(*Fault event: the pump alarm OK bit dropped, the pump goes to FAULT*)
tAlarmLost(CLK:= q_stPump.i_xAlarmOK);
IF tAlarmLost.Q THEN
    fbJson.StartObject();
    fbJson.AddKey('schema');
    fbJson.AddString('ST_KashiyamaDryPump.i_xAlarmOK');
    fbJson.AddKey('device');
    fbJson.AddString('FB_KashiyamaPump_G');
    fbJson.AddKey('alarm_ok');
    fbJson.AddBool(q_stPump.i_xAlarmOK);
    fbJson.AddKey('ilk_ok');
    fbJson.AddBool(q_stPump.xIlkOK);
    fbJson.AddKey('run_do');
    fbJson.AddBool(q_stPump.q_xRunDO);
    fbJson.AddKey('is_run');
    fbJson.AddBool(q_stPump.i_xIsRun);
    fbJson.CopyDocument(fbLogger.sJson, SIZEOF(fbLogger.sJson));
    fbLogger(sMsg:='Kashiyama dry pump lost alarm OK bit, pump fault.', eSevr:=TcEventSeverity.Critical);
    fbJson.ResetDocument();
END_IF]]></ST>
      </Implementation>
    </Action>
    <Method Name="M_Alarm" Id="{7e55e378-9ab6-4983-add4-a4faf7232b2c}">""", KASHI)

save(KASHI, t)

# --------------------------------------------------------------------- TD20 ---
t = load(TD20)

t = sub(t, """FUNCTION_BLOCK FB_TD20SerialDriver""", """(* This function block performs serial transactions with a Oerlikon TD20 pump controller.

    Usage: one instance per TD20 controller, called every scan with the EL6002 com
    buffers; pulse i_xExecute to read the controller status block.

    Objectives: run the parameter read sequence as an explicit step state machine
    and report every meaningful step transition and every transaction/driver fault
    through the project's shared logger (FB_LogMessage) as a structured event. The
    q_* outputs are kept unchanged for callers.

    History: 2026-11-30 - added shared logger events for step transitions and faults.
*)
FUNCTION_BLOCK FB_TD20SerialDriver""", TD20)

t = sub(t, """END_VAR
]]></Declaration>""", """    (* Diagnostics: shared logger, structured event payload and state tracking *)
    fbLogger : FB_LogMessage := (eSubsystem:=E_SubSystem.VACUUM); // Project logger
    fbJson : FB_JsonSaxWriter; // Builds the JSON payload of each event
    iPrevStep : INT; // Last logged step, drives the transition events
    sLogMsg : STRING; // Message text of the event being emitted
    eLogSevr : TcEventSeverity; // Severity of the event being emitted
END_VAR
]]></Declaration>""", TD20)

t = sub(t, """END_CASE

fbTD20Transaction(""", """END_CASE

(*Diagnostics: emit a structured event on every logged state transition*)
IF iStep <> iPrevStep THEN
    a_LogState();
    iPrevStep := iStep;
END_IF

fbTD20Transaction(""", TD20)

t = sub(t, """fbFormatString( sformat:=sDriverErrMesg,
    arg1:=F_INT(iStep),
    arg2:=F_WORD(fbTD20Transaction.q_wPKE),
    sOut => q_sResult);

a_ClearStatus();""", """fbFormatString( sformat:=sDriverErrMesg,
    arg1:=F_INT(iStep),
    arg2:=F_WORD(fbTD20Transaction.q_wPKE),
    sOut => q_sResult);

a_ClearStatus();

(*Report the fault through the shared logger*)
sLogMsg := CONCAT('TD20 serial driver failed in step ', INT_TO_STRING(iStep));
a_LogFault();""", TD20)

t = sub(t, """fbFormatString( sformat:=sTransactionErrMesg,
    arg1:=F_INT(iStep),
    arg2:=F_STRING(fbTD20Transaction.q_sResult),
    sOut => q_sResult);

a_ClearStatus();
q_xTimeout := fbTD20Transaction.q_xTimeout;""", """fbFormatString( sformat:=sTransactionErrMesg,
    arg1:=F_INT(iStep),
    arg2:=F_STRING(fbTD20Transaction.q_sResult),
    sOut => q_sResult);

a_ClearStatus();
q_xTimeout := fbTD20Transaction.q_xTimeout;

(*Report the fault through the shared logger*)
sLogMsg := CONCAT('TD20 serial transaction failed in step ', INT_TO_STRING(iStep));
a_LogFault();""", TD20)

t = sub(t, """  </POU>
</TcPlcObject>""", """    <Action Name="a_LogState" Id="{71aa164f-7700-4cd2-a2f3-da9e61dabfdc}">
      <Implementation>
        <ST><![CDATA[(* Emit a structured state transition event through the shared logger.

   Only the meaningful transitions are reported: the command being accepted (step
   10) and the transaction completing (step 8000). The intermediate parameter
   polling steps and the idle step are silent so a poll cycle does not flood the
   log; faults are reported by a_LogFault where they occur. *)
CASE iStep OF
    10:
        sLogMsg := 'TD20 serial transaction started.';
        eLogSevr := TcEventSeverity.Info;
    8000:
        sLogMsg := 'TD20 serial transaction completed.';
        eLogSevr := TcEventSeverity.Info;
ELSE
    sLogMsg := ''; //not a logged transition
END_CASE

IF sLogMsg <> '' THEN
    fbJson.StartObject();
    fbJson.AddKey('schema');
    fbJson.AddString('FB_TD20SerialDriver.iStep');
    fbJson.AddKey('device');
    fbJson.AddString('FB_TD20SerialDriver');
    fbJson.AddKey('previous_step');
    fbJson.AddDint(iPrevStep);
    fbJson.AddKey('step');
    fbJson.AddDint(iStep);
    fbJson.CopyDocument(fbLogger.sJson, SIZEOF(fbLogger.sJson));
    fbLogger(sMsg:=sLogMsg, eSevr:=eLogSevr);
    fbJson.ResetDocument();
END_IF]]></ST>
      </Implementation>
    </Action>
    <Action Name="a_LogFault" Id="{99059d16-740d-4de2-b94b-3357e56a8db9}">
      <Implementation>
        <ST><![CDATA[(* Emit a structured fault event through the shared logger.

   Called from the error helpers with sLogMsg already filled in, while iStep still
   holds the step that failed so the event names the failing step. q_sResult and
   q_xTimeout keep their existing meaning for callers. *)
fbJson.StartObject();
fbJson.AddKey('schema');
fbJson.AddString('FB_TD20SerialDriver.q_xError');
fbJson.AddKey('device');
fbJson.AddString('FB_TD20SerialDriver');
fbJson.AddKey('failed_step');
fbJson.AddDint(iStep);
fbJson.AddKey('timeout');
fbJson.AddBool(q_xTimeout);
fbJson.AddKey('pke_reply');
fbJson.AddUdint(fbTD20Transaction.q_wPKE);
fbJson.AddKey('result');
fbJson.AddString(q_sResult);
fbJson.CopyDocument(fbLogger.sJson, SIZEOF(fbLogger.sJson));
fbLogger(sMsg:=sLogMsg, eSevr:=TcEventSeverity.Error);
fbJson.ResetDocument();]]></ST>
      </Implementation>
    </Action>
  </POU>
</TcPlcObject>""", TD20)

save(TD20, t)

# ----------------------------------------------------------------- Pfeiffer ---
t = load(PFEI)

t = sub(t, """FUNCTION_BLOCK FB_PfeifferTransaction""", """(* This function block performs serial transactions with a Pfeiffer RC400 Pump controller.

    Usage: one instance per controller, called every scan with the EL6002 com
    buffers; pulse i_xExecute to send one request and read one reply.

    Objectives: run the request/reply exchange as an explicit step state machine and
    report every meaningful step transition and every fault through the project's
    shared logger (FB_LogMessage) as a structured event. The q_* outputs are kept
    unchanged for callers.

    History: 2026-11-30 - added shared logger events for step transitions and faults.
*)
FUNCTION_BLOCK FB_PfeifferTransaction""", PFEI)

t = sub(t, """    sRXParmNum: STRING;
END_VAR""", """    sRXParmNum: STRING;

    (* Diagnostics: shared logger, structured event payload and state tracking *)
    fbLogger : FB_LogMessage := (eSubsystem:=E_SubSystem.VACUUM); // Project logger
    fbJson : FB_JsonSaxWriter; // Builds the JSON payload of each event
    iPrevStep : INT; // Last logged step, drives the transition events
    sLogMsg : STRING; // Message text of the event being emitted
    eLogSevr : TcEventSeverity; // Severity of the event being emitted
END_VAR""", PFEI)

t = sub(t, """END_CASE]]></ST>""", """END_CASE

(*Diagnostics: emit a structured event on every logged state transition*)
IF iStep <> iPrevStep THEN
    a_LogState();
    iPrevStep := iStep;
END_IF]]></ST>""", PFEI)

t = sub(t, """  </POU>
</TcPlcObject>""", """    <Action Name="a_LogState" Id="{b78a616e-51e6-4ece-8400-6f2642e651aa}">
      <Implementation>
        <ST><![CDATA[(* Emit a structured state transition or fault event through the shared logger.

   Reported transitions: the command being accepted (step 10), the transaction
   completing (step 100) and the transaction failing (step 9000). The intermediate
   send and receive steps are silent so a poll cycle does not flood the log. The
   fault is logged on the transition to step 9000, where q_sResult and q_xTimeout
   already carry the reason; those q_* outputs keep their existing meaning. *)
CASE iStep OF
    10:
        sLogMsg := 'Pfeiffer serial transaction started.';
        eLogSevr := TcEventSeverity.Info;
    100:
        sLogMsg := 'Pfeiffer serial transaction completed.';
        eLogSevr := TcEventSeverity.Info;
    9000:
        sLogMsg := CONCAT('Pfeiffer serial transaction failed: ', q_sResult);
        eLogSevr := TcEventSeverity.Error;
ELSE
    sLogMsg := ''; //not a logged transition
END_CASE

IF sLogMsg <> '' THEN
    fbJson.StartObject();
    fbJson.AddKey('schema');
    fbJson.AddString('FB_PfeifferTransaction.iStep');
    fbJson.AddKey('device');
    fbJson.AddString('FB_PfeifferTransaction');
    fbJson.AddKey('previous_step');
    fbJson.AddDint(iPrevStep);
    fbJson.AddKey('step');
    fbJson.AddDint(iStep);
    fbJson.AddKey('address');
    fbJson.AddDint(i_iAddress);
    fbJson.AddKey('parameter');
    fbJson.AddDint(i_iParameterNum);
    fbJson.AddKey('timeout');
    fbJson.AddBool(q_xTimeout);
    fbJson.AddKey('result');
    fbJson.AddString(q_sResult);
    fbJson.CopyDocument(fbLogger.sJson, SIZEOF(fbLogger.sJson));
    fbLogger(sMsg:=sLogMsg, eSevr:=eLogSevr);
    fbJson.ResetDocument();
END_IF]]></ST>
      </Implementation>
    </Action>
  </POU>
</TcPlcObject>""", PFEI)

save(PFEI, t)
print("all edits applied")
