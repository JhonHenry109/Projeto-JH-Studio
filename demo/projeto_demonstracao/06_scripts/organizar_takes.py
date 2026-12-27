"""Exemplo fictício de script auxiliar. Não é executado pelo JH Studio."""


def nome_do_take(cena: str, take: int, fps: int = 30) -> str:
    return f"{cena}_take_{take:02d}_{fps}fps.mp4"


if __name__ == "__main__":
    print(nome_do_take("C01", 1))
