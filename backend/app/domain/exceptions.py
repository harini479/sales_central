class DomainError(Exception):
    """Base domain exception"""
    pass

class AuthenticationError(DomainError):
    pass

class AuthorizationError(DomainError):
    pass

class EntityNotFoundError(DomainError):
    pass

class ValidationError(DomainError):
    pass

class TenantConstraintError(DomainError):
    pass
