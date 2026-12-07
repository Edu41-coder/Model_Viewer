"""Etapa 2 — propiedades: con parámetros y shocks aleatorios, el equilibrio cumple las
ecuaciones estructurales y las identidades contables en los tres modos."""
import numpy as np
import pytest

from engine.model.params import Params, Shocks, coeffs
from engine.model.solver import solve

N_CASES = 300
TOL = 1e-11


def random_params(rng, mode):
    p = Params(
        Y_P=rng.uniform(1, 2000), c_lr=rng.uniform(0.5, 0.75), psi=rng.uniform(0.1, 0.25),
        gamma=rng.uniform(0.1, 0.25), x=rng.uniform(0.05, 0.4), im=rng.uniform(0.05, 0.4),
        r_bar=rng.uniform(0.0, 0.05), pi_star=rng.uniform(0.0, 0.08),
        pi_ext_bar=rng.uniform(0.0, 0.05), tau=rng.uniform(0.05, 0.35),
        tau_cyc=rng.uniform(0.05, 0.4), sigma_cyc=rng.uniform(0.05, 0.95),
        phi_Ir=rng.uniform(-2, -0.05), eta_x=rng.uniform(0.05, 1.5),
        eta_im=rng.uniform(-1.5, -0.05), im_cyc=rng.uniform(0, 0.6), nu=rng.uniform(0, 1),
        beta_pi=rng.uniform(1.0, 3.0), beta_gap=rng.uniform(0, 1.5),
        beta_efp=rng.uniform(0, 2.5), eta=rng.uniform(0.2, 20), theta=rng.uniform(0, 0.5),
    )
    # identidad de largo plazo: c + ψ + γ + x − im = 1 (D-12)
    if mode == "closed":
        p = p.with_(x=0.0, im=0.0, eta_x=0.0, eta_im=0.0, im_cyc=0.0, nu=0.0,
                    c_lr=1.0 - p.psi - p.gamma)
    else:
        p = p.with_(im=p.x - (1.0 - p.c_lr - p.psi - p.gamma))
    return p


def random_shocks(rng):
    names = ["gp", "tp", "ss", "pie_gap", "r_disc", "efp", "r_ext_dev", "rp_dev", "ln_tt",
             "px_dev", "pim_dev", "pi_ext_gap"]
    return Shocks(**{n: rng.uniform(-0.05, 0.05) for n in names})


def _cases(mode):
    rng = np.random.default_rng({"closed": 1, "flexible": 2, "fixed": 3}[mode])
    return [(random_params(rng, mode), random_shocks(rng)) for _ in range(N_CASES)]


@pytest.mark.parametrize("mode", ["closed", "flexible", "fixed"])
def test_accounting_identities(mode):
    for p, s in _cases(mode):
        r = solve(p, s, mode)
        nx = r.get("X", 0.0) - r.get("IM", 0.0)
        assert r["Y"] == pytest.approx(r["C"] + r["I"] + r["G"] + nx, rel=TOL, abs=TOL * p.Y_P)
        d = r["demand"]
        demand_sum = d["C"] + d["I"] + d["G"] + d.get("X", 0.0) - d.get("IM", 0.0)
        assert demand_sum == pytest.approx(r["gap"], abs=TOL)
        assert sum(r["components"].values()) == pytest.approx(r["gap"], abs=TOL)
        assert r["i"] == pytest.approx(r["r"] + r["pi"], abs=TOL)
        if mode != "closed":
            assert r["nx_ratio"] == pytest.approx(nx / p.Y_P, abs=TOL)


def test_closed_structural_equations():
    for p, s in _cases("closed"):
        r, c = solve(p, s, "closed"), coeffs(p)
        fp = s.gp - c.mpc * s.tp
        assert r["gap"] * c.sig_tilde_cyc == pytest.approx(p.phi_Ir * (r["r"] - p.r_bar) + fp, abs=TOL)   # (9)
        pi_e = p.pi_star + s.pie_gap
        assert r["pi"] == pytest.approx(pi_e + (r["gap"] - s.ss) / p.eta, abs=TOL)                        # (11)
        taylor = p.r_bar + pi_e + p.beta_pi * (r["pi"] - p.pi_star) + p.beta_gap * r["gap"] + s.r_disc
        assert r["i"] == pytest.approx(taylor, abs=TOL)                                                    # (10)


def test_flexible_structural_equations():
    for p, s in _cases("flexible"):
        r, c = solve(p, s, "flexible"), coeffs(p)
        efp, tt = s.efp_total, s.ln_tt_total
        fp = s.gp - c.mpc * s.tp
        assert c.k * r["gap"] == pytest.approx(
            c.D * (r["r"] - p.r_bar) + fp + c.eta_nx * efp + c.eta_nx_t * tt, abs=TOL)                   # (24), D-15
        pi_e = p.pi_star + s.pie_gap
        assert r["pi"] == pytest.approx(pi_e + (r["gap"] - s.ss) / p.eta + p.theta * efp, abs=TOL)       # (26)
        taylor = (p.r_bar + pi_e + p.beta_pi * (r["pi"] - p.pi_star) + p.beta_gap * r["gap"]
                  + p.beta_efp * efp + s.r_disc)
        assert r["i"] == pytest.approx(taylor, abs=TOL)                                                    # (25)
        assert r["q"] == pytest.approx(efp + p.r_bar - r["r"], abs=TOL)                                    # paridad


def test_fixed_structural_equations():
    for p, s in _cases("fixed"):
        r, c = solve(p, s, "fixed"), coeffs(p)
        efp, tt = s.efp_total, s.ln_tt_total
        fp = s.gp - c.mpc * s.tp
        pi_ext = p.pi_ext + s.pi_ext_gap
        assert c.k * r["gap"] == pytest.approx(
            p.phi_Ir * (r["r"] - p.r_bar) + fp + c.eta_nx * r["q"] + c.eta_nx_t * tt, abs=TOL)            # IS
        assert r["i"] == pytest.approx(p.r_bar + pi_ext + efp, abs=TOL)                                    # paridad
        assert r["pi"] == pytest.approx(pi_ext + (r["gap"] - s.ss) / p.eta + p.theta * efp, abs=TOL)     # Phillips
        assert r["q"] == pytest.approx(pi_ext - r["pi"], abs=TOL)


@pytest.mark.parametrize("mode", ["closed", "flexible", "fixed"])
def test_linearity_in_shocks(mode):
    """El modelo es lineal: el efecto de dos shocks juntos es la suma de sus efectos."""
    rng = np.random.default_rng(7)
    for p, _ in _cases(mode)[:50]:
        s1, s2 = random_shocks(rng), random_shocks(rng)
        s12 = Shocks(**{k: getattr(s1, k) + getattr(s2, k) for k in s1.__dataclass_fields__})
        base, r1, r2, r12 = (solve(p, s, mode) for s in (Shocks(), s1, s2, s12))
        for key in ("gap", "pi", "r", "Y"):
            assert r12[key] - base[key] == pytest.approx(
                (r1[key] - base[key]) + (r2[key] - base[key]), abs=TOL * max(1, p.Y_P))


def test_eml_expression_matches_trade_balance_response():
    """D-10: la expresión EML es la respuesta de nx a una relajación unitaria."""
    for p, _ in _cases("flexible")[:100]:
        base = solve(p, {}, "flexible")
        eased = solve(p, {"r_disc": -0.01}, "flexible")
        assert (eased["nx_ratio"] - base["nx_ratio"]) / 0.01 == pytest.approx(
            base["coeffs"]["eml"], abs=1e-9)


def test_efp_and_tt_subcomponents():
    p = Params(eta_x=0.4, eta_im=-0.4, im_cyc=0.3, nu=0.03, theta=0.1, x=0.08, im=0.06)
    a = solve(p, {"efp": 0.03, "ln_tt": -0.02}, "flexible")
    b = solve(p, {"r_ext_dev": 0.01, "rp_dev": 0.02, "px_dev": -0.05, "pim_dev": -0.03}, "flexible")
    for k in ("gap", "pi", "r", "q", "rpx", "rpim", "X", "IM"):
        assert a[k] == pytest.approx(b[k], abs=1e-14), k


def test_closed_equals_open_without_trade():
    """Sin comercio exterior (η = 0, im_cyc = 0) el modo flexible coincide con el cerrado."""
    for p, s in _cases("closed")[:100]:
        s = Shocks(gp=s.gp, tp=s.tp, ss=s.ss, pie_gap=s.pie_gap, r_disc=s.r_disc)
        c, o = solve(p, s, "closed"), solve(p, s, "flexible")
        for k in ("gap", "pi", "r", "i", "Y", "C", "I", "G"):
            assert o[k] == pytest.approx(c[k], abs=TOL * max(1, p.Y_P)), k


def test_long_run_identity_notice():
    p = Params(eta_x=0.4, eta_im=-0.4, x=0.08, im=0.06, c_lr=0.65, psi=0.18, gamma=0.15)
    ok = solve(p.with_(im=p.x - (1 - p.c_lr - p.psi - p.gamma)), {}, "flexible")
    assert "long_run_identity" not in [n["code"] for n in ok["notices"]]
    bad = solve(p.with_(c_lr=0.70), {}, "flexible")
    assert "long_run_identity" in [n["code"] for n in bad["notices"]]
