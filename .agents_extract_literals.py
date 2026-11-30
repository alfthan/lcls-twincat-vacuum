#!/usr/bin/env python3
"""Replace device-specific literals in the vacuum gauge/pump FBs with the
named constants declared in L2SIVacuum/GVLs/Constants.TcGVL.

Every replacement is asserted to occur exactly the expected number of times so
that a silently-missed or silently-duplicated site fails the run instead of
producing a half-converted file.  The original BOM and CRLF line endings are
preserved.
"""
import io
import sys

G = "L2SIVacuum/POUs/Functions/Gauges/"
P = "L2SIVacuum/POUs/Functions/Pumps/"

CONVECTRON_LOW_OLD = (
    "LREAL_TO_REAL( -0.02585 + 0.03767*V + 0.04563*EXPT(V,2)+ 0.1151*EXPT(V,3) "
    "- 0.04158*EXPT(V,4)+ 0.008737*EXPT(V,5))"
)
CONVECTRON_LOW_NEW = (
    "LREAL_TO_REAL( gc_rConvectronPoly0 + gc_rConvectronPoly1*V + gc_rConvectronPoly2*EXPT(V,2) "
    "+ gc_rConvectronPoly3*EXPT(V,3) + gc_rConvectronPoly4*EXPT(V,4) + gc_rConvectronPoly5*EXPT(V,5))"
)
CONVECTRON_MID_OLD = (
    "LREAL_TO_REAL((0.1031-0.02322*V+0.07229*EXPT(V,2))/"
    "(1-0.3986*V+0.07438*EXPT(V,2)-0.006866*EXPT(V,3)))"
)
CONVECTRON_MID_NEW = (
    "LREAL_TO_REAL((gc_rConvectronNumA0 + gc_rConvectronNumA1*V + gc_rConvectronNumA2*EXPT(V,2))/"
    "(gc_rConvectronDenB0 + gc_rConvectronDenB1*V + gc_rConvectronDenB2*EXPT(V,2) "
    "+ gc_rConvectronDenB3*EXPT(V,3)))"
)
CONVECTRON_HIGH_OLD = (
    "LREAL_TO_REAL((100.624-20.5623*V)/(1-0.37679*V+0.0348656*EXPT(V,2)))"
)
CONVECTRON_HIGH_NEW = (
    "LREAL_TO_REAL((gc_rConvectronNumC0 + gc_rConvectronNumC1*V)/"
    "(gc_rConvectronDenD0 + gc_rConvectronDenD1*V + gc_rConvectronDenD2*EXPT(V,2)))"
)

EDITS = {
    # ------------------------------------------------------------------ ITR90
    G + "FB_ITR90.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("rV := 10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;", 1),
        ("PG.rPRESS := (LREAL_TO_REAL(EXPT(10,(rV-7.75)/0.75+rC))) * rK;",
         "PG.rPRESS := (LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,(rV-gc_rITR90CurveOffset)/gc_rITR90CurveSlope+rC))) * rK;", 1),
        ("IF rV >= 0.5 AND rV <= 4.5 THEN",
         "IF rV >= gc_rITR90VDisconnected AND rV <= gc_rITR90VValidLoMax THEN", 1),
        ("ELSIF rV > 4.5 AND rV<= 9.9 THEN",
         "ELSIF rV > gc_rITR90VValidLoMax AND rV<= gc_rITR90VValidHiMax THEN", 1),
        ("ELSIF rV < 0.5 THEN",
         "ELSIF rV < gc_rITR90VDisconnected THEN", 1),
        ("PG.xPRESS_OK := (rV <=9.9 ) AND (rV>=0.5);",
         "PG.xPRESS_OK := (rV <=gc_rITR90VValidHiMax ) AND (rV>=gc_rITR90VDisconnected);", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
    ],
    # ------------------------------------------------------------------ IMG401
    G + "FB_IMG401.TcPOU": [
        ("    iTermBits: UINT := 30518 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL3174 ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("tStartupTimer(PT:=T#3S);",
         "tStartupTimer(PT:=gc_tGaugeStartupDelay);", 1),
        ("If (iTermBits=0) THEN iTermBits := 30518;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL3174;END_IF", 1),
        ("rV := 10*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;", 1),
        ("IG.rPRESS := LREAL_TO_REAL(EXPT(10,((rV*vBase)- vTorr)));",
         "IG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,((rV*vBase)- vTorr)));", 1),
        ("GaugeTurnOnTmr(IN:=IG.q_xHV_DIS, PT:=T#10S, Q=>IG.xTurnOnTime);",
         "GaugeTurnOnTmr(IN:=IG.q_xHV_DIS, PT:=gc_tGaugeTurnOnDelay, Q=>IG.xTurnOnTime);", 1),
        ("stateTimer(PT:=T#10S);",
         "stateTimer(PT:=gc_tPersistentWriteInterval);", 1),
    ],
    # ------------------------------------------------------------------ MKS355
    G + "FB_MKS355.TcPOU": [
        ("    iTermBits: UINT := 30518 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL3174 ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("tStartupTimer(PT:=T#3S);",
         "tStartupTimer(PT:=gc_tGaugeStartupDelay);", 1),
        ("If (iTermBits=0) THEN iTermBits := 30518;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL3174;END_IF", 1),
        ("rV := 10*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;", 1),
        ("IG.rPRESS := LREAL_TO_REAL(EXPT(10,((rV*vBase)- vTorr)));",
         "IG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,((rV*vBase)- vTorr)));", 1),
        ("GaugeTurnOnTmr(IN:=IG.q_xHV_DIS, PT:=T#10S, Q=>IG.xTurnOnTime);",
         "GaugeTurnOnTmr(IN:=IG.q_xHV_DIS, PT:=gc_tGaugeTurnOnDelay, Q=>IG.xTurnOnTime);", 1),
        ("stateTimer(PT:=T#10S);",
         "stateTimer(PT:=gc_tPersistentWriteInterval);", 1),
    ],
    # ------------------------------------------------------------------ MKS275
    G + "FB_MKS275.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("    Vlowest: REAL := 10;",
         "    Vlowest: REAL := gc_rAnalogFullScaleV;", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
        ("V := 10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;",
         "V := gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;", 1),
        (CONVECTRON_LOW_OLD, CONVECTRON_LOW_NEW, 2),
        (CONVECTRON_MID_OLD, CONVECTRON_MID_NEW, 1),
        (CONVECTRON_HIGH_OLD, CONVECTRON_HIGH_NEW, 1),
        ("ELSIF V >= rValidLoBoundary AND V < 2.842 THEN",
         "ELSIF V >= rValidLoBoundary AND V < gc_rConvectronVBreakLo THEN", 1),
        ("ELSIF V >= 2.842 AND V < 4.945 THEN",
         "ELSIF V >= gc_rConvectronVBreakLo AND V < gc_rConvectronVBreakMid THEN", 1),
        ("ELSIF V >= 4.945 AND V < rValidHiBoundary THEN",
         "ELSIF V >= gc_rConvectronVBreakMid AND V < rValidHiBoundary THEN", 1),
    ],
    # ------------------------------------------------------------------ CVM201
    G + "FB_CVM201.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("    Vlowest: REAL := 10;",
         "    Vlowest: REAL := gc_rAnalogFullScaleV;", 1),
        ("    PG.rVAC_SP := 5E-2;",
         "    PG.rVAC_SP := rDefaultVAC_SP;", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
        ("V := 10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;",
         "V := gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;", 1),
        (CONVECTRON_LOW_OLD, CONVECTRON_LOW_NEW, 2),
        (CONVECTRON_MID_OLD, CONVECTRON_MID_NEW, 1),
        (CONVECTRON_HIGH_OLD, CONVECTRON_HIGH_NEW, 1),
        ("ELSIF V >= rValidLoBoundary AND V < 2.842 THEN",
         "ELSIF V >= rValidLoBoundary AND V < gc_rConvectronVBreakLo THEN", 1),
        ("ELSIF V >= 2.842 AND V < 4.945 THEN",
         "ELSIF V >= gc_rConvectronVBreakLo AND V < gc_rConvectronVBreakMid THEN", 1),
        ("ELSIF V >= 4.945 AND V < rValidHiBoundary THEN",
         "ELSIF V >= gc_rConvectronVBreakMid AND V < rValidHiBoundary THEN", 1),
    ],
    # ------------------------------------------------------------------ MKS722
    G + "FB_MKS722.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
        ("rV := 10*INT_TO_REAL(VG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(VG.i_iPRESS_R)/iTermBits;", 1),
    ],
    # ------------------------------------------------------------------ MKS392
    G + "FB_MKS392.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("rV := 10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;", 1),
        ("PG.rPRESS := (LREAL_TO_REAL(EXPT(10,(2*rV)-11)));",
         "PG.rPRESS := (LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,(gc_rMKS9xxCurveSlope*rV)-gc_rMKS9xxCurveOffset)));", 1),
        ("IF rV >= 0.5 AND rV <= 3.5 THEN",
         "IF rV >= gc_rMKS392VValidMin AND rV <= gc_rMKS392VValidLoMax THEN", 1),
        ("ELSIF rV > 3.5 AND rV<= 6.5 THEN",
         "ELSIF rV > gc_rMKS392VValidLoMax AND rV<= gc_rMKS392VValidMax THEN", 1),
        ("ELSIF rV < 0.5 THEN",
         "ELSIF rV < gc_rMKS392VValidMin THEN", 1),
        ("PG.xPRESS_OK := (rV <=6.5 ) AND (rV>=0.5);",
         "PG.xPRESS_OK := (rV <=gc_rMKS392VValidMax ) AND (rV>=gc_rMKS392VValidMin);", 1),
    ],
    # ------------------------------------------------------------------ 972
    G + "FB_972.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
        ("rV := 10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits;", 1),
        ("IF (rV > 1) AND (rV <= 7) THEN",
         "IF (rV > gc_rMKS972VValidMin) AND (rV <= gc_rMKS972VValidMax) THEN", 1),
        ("PG.rPRESS := LREAL_TO_REAL(EXPT(10, 2*rV-11));",
         "PG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase, gc_rMKS9xxCurveSlope*rV-gc_rMKS9xxCurveOffset));", 1),
        ("IF (rV <= 1) THEN PG.eState := GaugeDisconnected;",
         "IF (rV <= gc_rMKS972VValidMin) THEN PG.eState := GaugeDisconnected;", 1),
    ],
    # ------------------------------------------------------------------ MKS909
    G + "FB_MKS909.TcPOU": [
        ("    iTermBits: UINT := 30518 ; // The terminal's maximum value in bits default el3174 as per vacuum architecture",
         "    iTermBits: UINT := gc_iTermBitsEL3174 ; // The terminal's maximum value in bits default el3174 as per vacuum architecture", 1),
        ("If (iTermBits=0) THEN iTermBits := 30518;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL3174;END_IF", 1),
        ("rV := 10*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(IG.i_iPRESS_R)/iTermBits;", 1),
        ("IF  (rV >= 0.1 AND rV <=8.7) THEN // as per manual",
         "IF  (rV >= gc_rMKS909VValidMin AND rV <=gc_rMKS909VValidMax) THEN // as per manual", 1),
        ("IG.rPRESS := LREAL_TO_REAL(EXPT(10, rV-10));",
         "IG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase, rV-gc_rMKS909CurveOffset));", 1),
        ("ELSIF rV > 8.7 AND rV < 10 THEN",
         "ELSIF rV > gc_rMKS909VValidMax AND rV < gc_rMKS909VOffMax THEN", 1),
    ],
    # ------------------------------------------------------------------ GCM
    G + "FB_GCM.TcPOU": [
        ("    iTermBits: UINT := 32767 ; // The terminal's maximum value in bits",
         "    iTermBits: UINT := gc_iTermBitsEL30xx ; // The terminal's maximum value in bits (Constants GVL)", 1),
        ("rMinPressure := PG.rFULL_SCALE * 5E-4;",
         "rMinPressure := PG.rFULL_SCALE * gc_rGCMMinPressureRatio;", 1),
        ("If (iTermBits=0) THEN iTermBits := 32767;END_IF",
         "If (iTermBits=0) THEN iTermBits := gc_iTermBitsEL30xx;END_IF", 1),
        ("rV :=MAX((10*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits),0);",
         "rV :=MAX((gc_rAnalogFullScaleV*INT_TO_REAL(PG.i_iPRESS_R)/iTermBits),0);", 1),
        ("PG.rPRESS := (PG.rFULL_SCALE/10)*rV;",
         "PG.rPRESS := (PG.rFULL_SCALE/gc_rAnalogFullScaleV)*rV;", 1),
    ],
    # ------------------------------------------------------------------ 937A
    G + "FB_MKS_937A.TcPOU": [
        ("rV := 10*INT_TO_REAL(VG.i_iPRESS_R)/32767;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(VG.i_iPRESS_R)/gc_iTermBitsEL30xx;", 1),
        ("VG.rPRESS := LREAL_TO_REAL(EXPT(10,rV/0.6-12));",
         "VG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,rV/gc_rMKS937CurveSlope-gc_rMKS937ACurveOffset));", 1),
        ("VG.xPRESS_OK := (rV <=9.6 ) AND (rV>=0.6); //legacy",
         "VG.xPRESS_OK := (rV <=gc_rMKS937VPressOkMax ) AND (rV>=gc_rMKS937VPressOkMin); //legacy", 1),
        ("IF (rV <=9.6 ) AND (rV>=0.6) THEN",
         "IF (rV <=gc_rMKS937VPressOkMax ) AND (rV>=gc_rMKS937VPressOkMin) THEN", 1),
        ("ELSIF rV >= 0.18 AND rV <= 0.22 THEN",
         "ELSIF rV >= gc_rMKS937VValidLoMin AND rV <= gc_rMKS937VValidLoMax THEN", 1),
        ("ELSIF rV >= 9.7 AND rV<= 9.9 THEN",
         "ELSIF rV >= gc_rMKS937VValidHiMin AND rV<= gc_rMKS937VValidHiMax THEN", 1),
        ("ELSIF rV < 0.18 THEN",
         "ELSIF rV < gc_rMKS937VValidLoMin THEN", 1),
    ],
    # ------------------------------------------------------------------ 937B
    G + "FB_MKS_937B.TcPOU": [
        ("rV := 10*INT_TO_REAL(VG.i_iPRESS_R)/32767;",
         "rV := gc_rAnalogFullScaleV*INT_TO_REAL(VG.i_iPRESS_R)/gc_iTermBitsEL30xx;", 1),
        ("VG.rPRESS := LREAL_TO_REAL(EXPT(10,(rV-7.2)/0.6));",
         "VG.rPRESS := LREAL_TO_REAL(EXPT(gc_rLogDecadeBase,(rV-gc_rMKS937BCurveOffset)/gc_rMKS937CurveSlope));", 1),
        ("VG.xPRESS_OK := (rV <=9.6 ) AND (rV>=0.6);",
         "VG.xPRESS_OK := (rV <=gc_rMKS937VPressOkMax ) AND (rV>=gc_rMKS937VPressOkMin);", 1),
        ("IF (rV <=9.7 ) AND (rV>=0.6) THEN",
         "IF (rV <=gc_rMKS937BVValidMax ) AND (rV>=gc_rMKS937VPressOkMin) THEN", 1),
        ("ELSIF rV >= 0.18 AND rV <= 0.22 THEN",
         "ELSIF rV >= gc_rMKS937VValidLoMin AND rV <= gc_rMKS937VValidLoMax THEN", 1),
        ("ELSIF rV > 9.7 AND rV<= 9.9 THEN",
         "ELSIF rV > gc_rMKS937VValidHiMin AND rV<= gc_rMKS937VValidHiMax THEN", 1),
        ("ELSIF rV < 0.18 THEN",
         "ELSIF rV < gc_rMKS937VValidLoMin THEN", 1),
    ],
    # ------------------------------------------------------------------ TurboDrive
    P + "FB_PTM_TurboDrive.TcPOU": [
        ("iq_stPTM.i_rCurrentMon := WORD_TO_INT(i_st_TD20_RBK.wMotorCurrent_P5)*0.1; "
         "(*Current in units 0.1 A, TD20 manual page 23*)",
         "iq_stPTM.i_rCurrentMon := WORD_TO_INT(i_st_TD20_RBK.wMotorCurrent_P5)*gc_rTD20CurrentScale; "
         "(*Motor current scaling, TD20 manual page 23*)", 1),
        ("iq_stPTM.i_diPwr := LREAL_TO_DINT(WORD_TO_DINT(i_st_TD20_RBK.wMotorCurrent_P5 "
         "* i_st_TD20_RBK.wVoltage_P4)*0.01); "
         "(*Current in units 0.1 A and voltage in units 0.1V, TD20 manual page 23*)",
         "iq_stPTM.i_diPwr := LREAL_TO_DINT(WORD_TO_DINT(i_st_TD20_RBK.wMotorCurrent_P5 "
         "* i_st_TD20_RBK.wVoltage_P4)*gc_rTD20PowerScale); "
         "(*0.1 A * 0.1 V counts, TD20 manual page 23*)", 1),
    ],
    # ------------------------------------------------------------------ Ebara
    P + "FB_PTM_Ebara.TcPOU": [
        ("IF iq_stPTM.i_iRawSpeed / (EXPT(2,i_iADCBits)-1) * 10 >= 0.2 THEN "
         "//Speed reading appears to zero at ~0.16V",
         "IF iq_stPTM.i_iRawSpeed / (EXPT(gc_iADCBase,i_iADCBits)-1) * gc_rAnalogFullScaleV "
         ">= gc_rEbaraSpeedStartThresholdV THEN //Speed reading appears to zero at ~0.16V", 1),
        ("iq_stPTM.i_diCurSpd := LREAL_TO_DINT(iq_stPTM.i_iRawSpeed/(EXPT(2,i_iADCBits)-1)*67000);\r\n"
         "//V (AI/(2^{# ADC bits} -1 ) * 10[ADC 10V scaling]) * (33600 [Max RPM] - 100) / 5",
         "iq_stPTM.i_diCurSpd := LREAL_TO_DINT(iq_stPTM.i_iRawSpeed/(EXPT(gc_iADCBase,i_iADCBits)-1)"
         "*gc_rEbaraMaxSpeedRpm);\r\n"
         "//Speed = AI/(2^{# ADC bits} -1 ) * gc_rEbaraMaxSpeedRpm (rpm at ADC full scale)", 1),
    ],
    # ------------------------------------------------------------------ Ebara 011M
    P + "FB_PTM_Ebara_011M.TcPOU": [
        ("    q_iSpeedSet  := LIMIT(0, DINT_TO_INT((iq_stPTM.q_iSpeedSet - i_iMinSpeed) / i_iMaxSpeed "
         "*16383/5),16383); //Max output 5V",
         "    q_iSpeedSet  := LIMIT(0, DINT_TO_INT((iq_stPTM.q_iSpeedSet - i_iMinSpeed) / i_iMaxSpeed "
         "*gc_iEbaraADCCounts/gc_iEbaraSpeedFullScaleV),gc_iEbaraADCCounts); //Max output 5V", 1),
        ("iq_stPTM.i_diCurSpd := LREAL_TO_DINT(560*LREAL_TO_DINT(i_iRawSpeed)/16383);"
         "//(560*(INT_TO_REAL(i_iRawSpeed)/16383));// Manual page 28 (DC 0 to 5V -> 100 to 560Hz Rated Rotational Speed )\r\n"
         "(*IF i_iRawSpeed / (EXPT(2,i_iADCBits)-1) * 10 >= 0.2 THEN //Speed reading appears zero at ~0.16V\r\n"
         "iq_stPTM.i_diCurSpd := LREAL_TO_DINT(560*LREAL_TO_DINT(i_iRawSpeed)/16383);\r\n"
         "//iq_stPTM.i_diCurSpd := LREAL_TO_DINT(i_iRawSpeed/(EXPT(2,i_iADCBits)-1)*67000);\r\n"
         "//V (AI/(2^{# ADC bits} -1 ) * 10[ADC 10V scaling]) * (33600 [Max RPM] - 100) / 5\r\n"
         "ELSE\r\n"
         "    iq_stPTM.i_diCurSpd := 0;\r\n"
         "END_IF*)",
         "iq_stPTM.i_diCurSpd := LREAL_TO_DINT(i_iMaxSpeed*LREAL_TO_DINT(i_iRawSpeed)/gc_iEbaraADCCounts);"
         " // Manual page 28 (DC 0 to 5V -> 100 to 560Hz Rated Rotational Speed )", 1),
    ],
}

failures = []
for path, edits in EDITS.items():
    raw = open(path, "rb").read()
    text = raw.decode("utf-8-sig")
    for old, new, expected in edits:
        count = text.count(old)
        if count != expected:
            failures.append("%s: expected %d occurrence(s) of %r, found %d"
                            % (path, expected, old[:70], count))
            continue
        text = text.replace(old, new)
    if not failures:
        open(path, "wb").write(b"\xef\xbb\xbf" + text.encode("utf-8"))

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("all %d files converted" % len(EDITS))
