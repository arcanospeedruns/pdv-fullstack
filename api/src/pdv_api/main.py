import logging

import uvicorn

from pdv_api.app import create_app
from pdv_api.config.env import Env


def main() -> None:
    env = Env()
    logging.basicConfig(
        level=env.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    # access_log desligado: o request_log já registra cada requisição.
    uvicorn.run(create_app(env), host=env.host, port=env.port, log_config=None, access_log=False)


if __name__ == "__main__":
    main()
