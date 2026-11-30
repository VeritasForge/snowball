class DomainException(Exception):
    pass

class EntityNotFoundException(DomainException):
    pass

class InsufficientFundsException(DomainException):
    pass

class InvalidActionException(DomainException):
    pass

class PriceHistoryNotFound(Exception):
    """외부가 "없는 종목"이라고 답함."""

class PriceHistoryUnavailable(Exception):
    """시간 초과·연결 오류 등 일시적 실패."""
