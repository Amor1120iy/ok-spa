"""One activity run, sharing the training ledger across restarts."""
from src.pending_charges import PendingChargeError, default_ledger


def valid_limit(value):
    return type(value) is int and 0 <= value <= 99


class ClaimBudget:
    def __init__(self, task, limit, stop, ledger=None):
        self.limit = limit if valid_limit(limit) else 0
        self.remaining = self.limit
        self.confirmed = 0
        self.task = task
        self.stop = stop
        self.ledger = ledger if ledger is not None else default_ledger()
        self.pending = None

    def preflight(self):
        """Check before navigation. begin() checks again immediately before input."""
        if self.remaining and self.ledger.snapshot().blocked:
            raise self.stop("存在待核记录或文件损坏，请先核对，不启动新的领奖任务")

    def dispatch(self, click, *, kind="activity_reward", **detail):
        if not self.remaining or self.pending:
            raise self.stop("领奖次数已用完或存在待核记录")
        try:
            detail.update(limit=self.limit, attempt=self.limit - self.remaining + 1)
            self.pending = self.ledger.begin(kind, task=self.task, detail=detail)["id"]
        except (PendingChargeError, OSError) as exc:
            raise self.stop("无法登记领奖，请检查待核记录") from exc
        self.remaining -= 1
        click()
        try:
            if not self.ledger.mark_dispatched(self.pending):
                raise self.stop("领奖状态未保存，请核对待核记录")
        except (PendingChargeError, OSError) as exc:
            raise self.stop("保存领奖状态失败，请核对待核记录") from exc

    def received(self):
        try:
            if not self.pending or not self.ledger.settle(self.pending):
                raise self.stop("无法核销领奖，请检查待核记录")
        except (PendingChargeError, OSError) as exc:
            raise self.stop("保存领奖回执失败，请核对待核记录") from exc
        self.pending = None
        self.confirmed += 1

    def with_pending(self, message):
        """Append the open pending-record id to a user-facing exit message."""
        if self.pending and self.pending not in message:
            separator = "" if message.endswith("。") else " " if message.endswith(".") else "。"
            return f"{message}{separator}请核对待核记录 {self.pending}"
        return message

    def check_complete(self):
        if self.pending:
            raise self.stop(f"领奖结果不明，请核对待核记录 {self.pending}")
