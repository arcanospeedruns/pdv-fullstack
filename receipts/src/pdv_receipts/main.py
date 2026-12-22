import logging

import uvicorn

from pdv_receipts.app import create_app
from pdv_receipts.env import Env


def main() -> None:
    env = Env()
    logging.basicConfig(
        level=env.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    # O pika registra cada tentativa de conexão, com o erro inteiro. O aviso do consumer já basta.
    logging.getLogger("pika").setLevel(logging.CRITICAL)
    # access_log desligado: o request_log já registra cada requisição.
    uvicorn.run(create_app(env), host=env.host, port=env.port, log_config=None, access_log=False)


if __name__ == "__main__":
    main()
