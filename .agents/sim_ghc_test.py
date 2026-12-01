"""Cycle-accurate simulation of FB_MKS355 driven by the proposed FB_GHC_Test sequence.

Models:
  - %Q -> %I copy latency of 1 task cycle for the test's injected signals
  - one FB_MKS355 call per cycle (end of PRG_Test suite body)
  - FB_MKS355 body order: state machine -> interlock -> xPRESS_OK -> IO()
"""
import math

V_DISCONNECTED = 0.001
V_GAUGE_OFF = 10.0
R_DEADBAND = 1.0
G_VBASE = 1.0
V_TORR = 10.0
R_MIN_PRESSURE = 1e-10
C_DEFAULT_PRESSURE = 0.0

OFF, GAUGE_DISCONNECTED, OOR, PRESS_INVALID, STARTING, VALID, VALID_HI, VALID_LO = range(8)


def v_to_int(analog):
    """UnitTests/Functions/V_TO_INT: 0..10 V -> 0..32767."""
    return int(analog * 32767 / 10)  # REAL_TO_INT truncates toward zero for TC-relevant code paths


class MKS355:
    def __init__(self):
        self.term_bits = 30518          # default in FB_MKS355
        self.i_press = 0                # %I* (copied from the test's %Q* one cycle later)
        self.i_hv_on = False            # %I*
        # IG : ST_VG
        self.e_state = OFF
        self.r_press = 0.0
        self.x_hv_sw = False
        self.q_x_hv_dis = False
        self.x_press_ok = False
        self.x_ilk_ok = False
        self.r_pro_sp = 0.001
        self.r_hys_pr = 0.001
        self.r_vac_sp = 0.001
        self.ig_i_press = 0
        self.ig_i_hv_on = False
        self.ig_q_x_hv_dis = False
        self.r_v = 0.0

    def m_hve(self, enable):
        self.x_hv_sw = enable

    def m_set_bits(self, bits):
        self.term_bits = bits

    def call(self):
        # --- pressure readback (uses IG.i_iPRESS_R soft-linked by IO() last cycle)
        self.r_v = 10.0 * self.ig_i_press / self.term_bits
        rv = self.r_v
        # --- gauge state machine
        if rv <= V_DISCONNECTED and self.ig_i_hv_on and self.ig_q_x_hv_dis:
            self.e_state, self.r_press = VALID_LO, R_MIN_PRESSURE
        elif rv <= V_DISCONNECTED and not self.ig_i_hv_on and self.ig_q_x_hv_dis:
            self.e_state, self.r_press = GAUGE_DISCONNECTED, C_DEFAULT_PRESSURE
        elif V_DISCONNECTED < rv < (V_GAUGE_OFF - R_DEADBAND) and self.ig_i_hv_on and self.ig_q_x_hv_dis:
            self.e_state = VALID
            self.r_press = 10 ** ((rv * G_VBASE) - V_TORR)
        elif rv >= (V_GAUGE_OFF - R_DEADBAND):
            self.e_state, self.r_press = OFF, C_DEFAULT_PRESSURE
        else:
            self.e_state, self.r_press = OOR, C_DEFAULT_PRESSURE
        # --- ion gauge protection (PG passed in by the test)
        if self.pg_press <= self.r_pro_sp and self.pg_ok:
            self.q_x_hv_dis = self.x_hv_sw
            self.x_ilk_ok = True
        elif self.q_x_hv_dis:
            if (self.r_press > (self.r_pro_sp + self.r_hys_pr)
                    or self.pg_press > (self.r_pro_sp + self.r_hys_pr)):
                self.q_x_hv_dis = False
                self.x_hv_sw = False
        else:
            self.q_x_hv_dis = False
            self.x_hv_sw = False
            self.x_ilk_ok = False
        # --- pressure OK / at vacuum
        self.x_press_ok = self.e_state in (VALID, VALID_LO)
        # --- IO(): soft link the terminal I/O
        self.ig_i_press = self.i_press
        self.ig_i_hv_on = self.i_hv_on
        self.ig_q_x_hv_dis = self.q_x_hv_dis


class Suite:
    """Proposed FB_GHC_Test."""

    def __init__(self):
        self.cycle = 0
        self.pg_press = 0.0
        self.pg_ok = False
        self.q_press = 0          # This^.i_iPRESS_R  AT %Q*
        self.q_hv_on = False      # This^.i_xHV_ON    AT %Q*
        self.prev_q_press = 0
        self.prev_q_hv_on = False
        self.fb = MKS355()
        self.failures = []
        self.finished = []
        self.started = []

    # ---- assertion helpers
    def _cur(self, name):
        if name not in self.started:
            self.started.append(name)

    def assert_true(self, cond, name, msg):
        if not cond:
            self.failures.append(f"cycle {self.cycle} [{name}] {msg}")

    def assert_false(self, cond, name, msg):
        if cond:
            self.failures.append(f"cycle {self.cycle} [{name}] {msg}")

    def assert_equals(self, expected, actual, name, msg, delta=None):
        if delta is None:
            ok = expected == actual
        else:
            ok = abs(expected - actual) <= delta
        if not ok:
            self.failures.append(f"cycle {self.cycle} [{name}] {msg}: expected {expected}, got {actual}")

    def finish(self, name):
        self.finished.append((name, self.cycle))

    # ---- suites
    def m_init(self):
        self._cur('MKS355_Startup')
        if self.cycle == 1:
            self.fb.m_set_bits(32767)
            self.pg_press, self.pg_ok = 1e-4, True
            self.q_press = v_to_int(0.0)
            self.q_hv_on = True
            self.fb.m_hve(True)
            self.assert_true(self.fb.x_hv_sw, 'MKS355_Startup', 'xHV_SW not set')
        elif self.cycle == 2:
            self.assert_true(self.fb.q_x_hv_dis, 'MKS355_Startup', 'q_xHV_DIS not set')
            self.finish('MKS355_Startup')

    def m_interlock(self):
        for n in ('MKS355_Interlock_Active', 'MKS355_Interlock_OK', 'MKS355_Interlock_Lost'):
            self._cur(n)
        if self.cycle == 3:
            self.pg_press, self.pg_ok = 1e-1, True
            self.fb.m_hve(True)
        elif self.cycle == 4:
            self.assert_false(self.fb.x_hv_sw, 'MKS355_Interlock_Active',
                              'HV not refused above rPRO_SP')
            self.assert_false(self.fb.q_x_hv_dis, 'MKS355_Interlock_Active',
                              'HV enable not refused above rPRO_SP')
            self.finish('MKS355_Interlock_Active')
        elif self.cycle == 5:
            self.pg_press = 1e-4
            self.fb.m_hve(True)
        elif self.cycle == 6:
            self.assert_true(self.fb.x_hv_sw, 'MKS355_Interlock_OK', 'xHV_SW not re-enabled')
            self.assert_true(self.fb.q_x_hv_dis, 'MKS355_Interlock_OK', 'q_xHV_DIS not re-enabled')
            self.assert_true(self.fb.x_ilk_ok, 'MKS355_Interlock_OK', 'xILKOk not TRUE')
            self.finish('MKS355_Interlock_OK')
        elif self.cycle == 7:
            self.pg_press, self.pg_ok = 1e-1, False
        elif self.cycle == 8:
            self.assert_false(self.fb.x_hv_sw, 'MKS355_Interlock_Lost', 'xHV_SW not dropped')
            self.assert_false(self.fb.q_x_hv_dis, 'MKS355_Interlock_Lost', 'q_xHV_DIS not dropped')
            self.finish('MKS355_Interlock_Lost')

    def m_check_range(self):
        self._cur('MKS355_Check_Range')
        c = self.cycle
        if c == 12:
            self._cur('MKS355_Range_Valid')
            self.pg_press, self.pg_ok = 1e-4, True
            self.fb.m_hve(True)
            self.q_press = v_to_int(1.0)
        elif c == 16:
            self._cur('MKS355_Range_Valid')
            self.assert_true(self.fb.x_press_ok, 'MKS355_Range_Valid', 'xPRESS_OK not set')
            self.assert_equals(VALID, self.fb.e_state, 'MKS355_Range_Valid', 'eState')
            self.assert_equals(1e-9, self.fb.r_press, 'MKS355_Range_Valid', 'rPRESS', 1e-10)
            self.finish('MKS355_Range_Valid')
        elif c == 20:
            self._cur('MKS355_Range_ValidLo')
            self.q_press = v_to_int(0.001)
        elif c == 24:
            self._cur('MKS355_Range_ValidLo')
            self.assert_true(self.fb.x_press_ok, 'MKS355_Range_ValidLo', 'xPRESS_OK not set')
            self.assert_equals(VALID_LO, self.fb.e_state, 'MKS355_Range_ValidLo', 'eState')
            self.assert_equals(1e-10, self.fb.r_press, 'MKS355_Range_ValidLo', 'rPRESS', 1e-10)
            self.finish('MKS355_Range_ValidLo')
        elif c == 28:
            self._cur('MKS355_Range_Off')
            self.q_press = v_to_int(10.0)
        elif c == 32:
            self._cur('MKS355_Range_Off')
            self.assert_false(self.fb.x_press_ok, 'MKS355_Range_Off', 'xPRESS_OK set')
            self.assert_equals(OFF, self.fb.e_state, 'MKS355_Range_Off', 'eState')
            self.assert_equals(0.0, self.fb.r_press, 'MKS355_Range_Off', 'rPRESS', 1e-10)
            self.finish('MKS355_Range_Off')
        elif c == 36:
            self._cur('MKS355_Range_Disconnected')
            self.q_hv_on = False          # HV-on feedback lost
            self.q_press = v_to_int(0.0)
        elif c == 40:
            self._cur('MKS355_Range_Disconnected')
            self.assert_false(self.fb.x_press_ok, 'MKS355_Range_Disconnected', 'xPRESS_OK set')
            self.assert_equals(GAUGE_DISCONNECTED, self.fb.e_state, 'MKS355_Range_Disconnected', 'eState')
            self.assert_equals(0.0, self.fb.r_press, 'MKS355_Range_Disconnected', 'rPRESS', 1e-10)
            self.finish('MKS355_Range_Disconnected')
            self.finish('MKS355_Check_Range')

    def m_self_protection(self):
        self._cur('MKS355_SelfProtection')
        c = self.cycle
        if c == 44:
            self.q_hv_on = True
            self.fb.m_hve(True)
            self.pg_press = 1.5e-3        # inside the hysteresis band
        elif c == 48:
            self.assert_true(self.fb.x_hv_sw, 'MKS355_SelfProtection', 'HV dropped inside hysteresis band')
            self.assert_true(self.fb.q_x_hv_dis, 'MKS355_SelfProtection', 'HV enable dropped inside band')
            self.pg_press = 5e-3          # above rPRO_SP + rHYS_PR
        elif c == 52:
            self.assert_false(self.fb.x_hv_sw, 'MKS355_SelfProtection', 'HV not dropped above rPRO_SP+rHYS_PR')
            self.assert_false(self.fb.q_x_hv_dis, 'MKS355_SelfProtection', 'HV enable not dropped above band')
            self.pg_press = 1e-4
            self.fb.m_hve(True)
        elif c == 56:
            self.assert_true(self.fb.x_hv_sw, 'MKS355_SelfProtection', 'HV not re-armed')
            self.assert_true(self.fb.q_x_hv_dis, 'MKS355_SelfProtection', 'HV enable not re-armed')
            self.finish('MKS355_SelfProtection')

    def step(self):
        self.cycle += 1
        # %Q -> %I process-image copy of what the suite wrote in the *previous* cycle
        self.fb.i_press = self.prev_q_press
        self.fb.i_hv_on = self.prev_q_hv_on
        self.m_init()
        self.m_interlock()
        self.m_check_range()
        self.m_self_protection()
        self.fb.pg_press = self.pg_press
        self.fb.pg_ok = self.pg_ok
        self.fb.call()
        self.prev_q_press = self.q_press
        self.prev_q_hv_on = self.q_hv_on


s = Suite()
for _ in range(70):
    s.step()

print("finished:", sorted(s.finished, key=lambda t: t[1]))
started = set(s.started)
finished_names = [n for n, _ in s.finished]
print("started but never finished:", sorted(started - set(finished_names)))
print("failures:", s.failures if s.failures else "NONE")
