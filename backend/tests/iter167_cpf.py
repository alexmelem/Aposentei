"""Iter167: gera CPF válido aleatório para criar conta TEST_ pela tela /(auth)/pin."""
import random


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = (s * 10) % 11
        n.append(0 if d == 10 else d)
    return "".join(map(str, n))


if __name__ == "__main__":
    print(cpf(), cpf())
