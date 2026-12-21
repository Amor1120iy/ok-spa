"""One activity run, sharing the training ledger across restarts."""
from src.pending_charges import PendingChargeError, default_ledger


def valid_limit(value):
    return type(value) is int and 0 <= value <= 99


class ClaimBudget:
    def __init__(self, task, limit, stop, ledger=None):
        self.remaining = limit if valid_limit(limit) else 0
        self.task = task
        self.stop = stop
        self.ledger = ledger if ledger is not None else default_ledger()
        self.pending = None

    def dispatch(self, click, **detail):
        if not self.remaining or self.pending:
            raise self.stop("领奖次数已用完或存在待核记录")
        try:
            self.pending = self.ledger.begin("activity_reward", task=self.task, detail=detail)["id"]
        except (PendingChargeError, OSError) as exc:
            raise self.stop("无法登记领奖，请检查待核记录") from exc
        self.remaining -= 1
        click()
        if not self.ledger.mark_dispatched(self.pending):
            raise self.stop("领奖状态未保存，请核对待核记录")

    def received(self):
        if not self.pending or not self.ledger.settle(self.pending):
            raise self.stop("无法核销领奖，请检查待核记录")
        self.pending = None
