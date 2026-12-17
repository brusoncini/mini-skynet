
from core.llm import LocalLLM
import requests


def main():
    llm = LocalLLM()

    print("=" * 50)
    print("MINI SKYNET - V0.1.0")
    print("Sistema de Inteligência Artificial Local")
    print("=" * 50)
    print("Status: Interface inicializada")
    print("Modelo:", llm.model)
    print("Digite /exit para encerrar.\n")

    while True:
        try:
            prompt = input("Você > ").strip()

            if prompt.lower() == "/exit":
                print("MINI SKYNET encerrada.")
                break

            if not prompt:
                continue

            print("\nMINI SKYNET processando...\n")

            response = llm.generate(prompt)

            print(f"MINI SKYNET > {response}\n")

        except requests.exceptions.RequestException as error:
            print(f"Erro de comunicação: {error}\n")

        except (KeyboardInterrupt, EOFError):
            print("\nSistema encerrado.")
            break


if __name__ == "__main__":
    main()
