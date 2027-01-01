"""Independent synthetic expectation model. No database or transport dependency."""
from collections import Counter


def observe(expected, effects, settlements, jobs, balance, received):
    """Compare committed tuples with expectations; return bounded counts only."""
    wanted = Counter((tenant, operation, amount) for tenant, operation, amount, accepted in expected if accepted)
    wanted_settlements = Counter((tenant, operation, accepted) for tenant, operation, _, accepted in expected)
    actual = Counter(effects)
    actual_settlements = Counter(settlements)
    job_effects = Counter((tenant, operation, amount) for tenant, operation, amount, _ in jobs)
    missing = sum((wanted - actual).values())
    unexpected = sum((actual - wanted).values())
    return {
        'received': received,
        'reservations': len(effects),
        'remaining': balance,
        'expected_balance': 8 - sum(amount * n for (_, _, amount), n in wanted.items()),
        'missing_effects': missing,
        'unexpected_effects': unexpected,
        'settlement_errors': sum((wanted_settlements - actual_settlements).values()) + sum((actual_settlements - wanted_settlements).values()),
        'job_errors': sum((wanted - job_effects).values()) + sum((job_effects - wanted).values()),
        'pending_jobs': sum(not finished for _, _, _, finished in jobs),
        'settled': all(finished for _, _, _, finished in jobs),
    }


EXPECTED = [('tenant-1', key, 1, True) for key in 'ABCDEF']
# Transport events and business operation identity are separate fields.
EVENTS = [{'tenant': 'tenant-1', 'event': 'event-' + k, 'operation': k, 'amount': 1, 'accepted': True}
          for k in 'ABCDEF'] * 2
