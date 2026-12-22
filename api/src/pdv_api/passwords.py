from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Argon2id com os parâmetros padrão da biblioteca. O sal e os parâmetros vão dentro do hash.
_hasher = PasswordHasher()
# Hash de uma senha qualquer, para gastar o mesmo tempo quando o usuário não existe.
_unknown_user_hash = _hasher.hash("usuario-inexistente")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Sem hash (usuário não existe), faz a conta mesmo assim e devolve False.

    Responder mais rápido nesse caso contaria quais usuários existem.
    """
    try:
        _hasher.verify(password_hash or _unknown_user_hash, password)
    except VerifyMismatchError:
        return False
    return password_hash is not None
