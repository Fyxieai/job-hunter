"""Real hourly pay: what a job actually pays per hour away from home, after childcare and commute.

usage: real_pay.py --wage 15 --hours 40 --commute-min 25 --commute-miles 10 --childcare 300
       real_pay.py --wage 20 --hours 30 --remote
       real_pay.py --test
Taxes are left out on purpose: they hit both jobs about the same, so they don't change which one wins.
"""
import argparse, sys

COST_PER_MILE = 0.25  # gas + wear, not the full IRS rate; conservative so we don't overstate the commute


def real_hourly(wage, hours, commute_min=0, commute_miles=0, childcare=0, days=5):
    """Weekly take-home after childcare + driving, divided by all hours spent on the job incl. driving."""
    commute_hours = commute_min * 2 * days / 60
    take_home = wage * hours - childcare - commute_miles * 2 * days * COST_PER_MILE
    return take_home / (hours + commute_hours), take_home, hours + commute_hours


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--wage", type=float)
    p.add_argument("--hours", type=float)
    p.add_argument("--commute-min", type=float, default=0, help="minutes one way")
    p.add_argument("--commute-miles", type=float, default=0, help="miles one way")
    p.add_argument("--childcare", type=float, default=0, help="weekly childcare cost this job forces")
    p.add_argument("--days", type=int, default=5)
    p.add_argument("--remote", action="store_true", help="no commute; childcare still counts if passed")
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    if a.test:
        return _test()
    if a.wage is None or a.hours is None:
        p.error("--wage and --hours are required")
    if a.remote:
        a.commute_min = a.commute_miles = 0
    rate, take_home, away = real_hourly(a.wage, a.hours, a.commute_min, a.commute_miles, a.childcare, a.days)
    print(f"Paper: ${a.wage:.2f}/hr x {a.hours:g}h = ${a.wage * a.hours:,.0f}/wk")
    print(f"Kept after childcare + driving: ${take_home:,.0f}/wk")
    print(f"Hours away from home (incl. driving): {away:.1f}/wk")
    print(f"REAL HOURLY: ${rate:.2f}/hr")


def _test():
    # Example: Nike $15/hr in person vs $20/hr remote.
    nike, _, away = real_hourly(15, 40, commute_min=25, commute_miles=10, childcare=300)
    remote, _, _ = real_hourly(20, 30)
    assert round(nike, 2) == 6.23, nike
    assert remote == 20 and round(away, 1) == 44.2
    print("ok: Nike $15 -> $%.2f real, remote $20 -> $%.2f real" % (nike, remote))


if __name__ == "__main__":
    sys.exit(main())
