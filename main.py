
import requests
import logging
from pathlib import Path
from core.agent import Agent

from config.settings import VERSION, NAME, DEBUG_MODE


def show_help():
    print("\nCOMANDOS DISPONÍVEIS")
    print("/help   - Exibir comandos")
    print("/clear  - Limpar memória")
    print("/stats  - Exibir métricas")
    print("/status - Exibir informações")
    print("/exit   - Encerrar sistema\n")


def show_stats(llm):

    metrics = llm.last_metrics

    if not metrics:
        print("\nNenhuma métrica disponível.\n")
        return

    print("\n--- TELEMETRIA ---")
    print(f"Tokens de entrada: {metrics['input_tokens']}")
    print(f"Tokens gerados: {metrics['tokens']}")
    print(
        f"Velocidade: "
        f"{metrics['tokens_per_second']:.2f} tokens/s"
    )
    print(
        f"Tempo de geração: "
        f"{metrics['generation_time']:.2f}s"
    )
    print(
        f"Tempo total: "
        f"{metrics['total_time']:.2f}s"
    )
    print("------------------\n")


def main():

    logging.basicConfig(level=logging.DEBUG if DEBUG_MODE else logging.WARNING)
    llm = Agent(Path(__file__).resolve().parent / "workspace", approve=lambda message: input(f"\n{message} [s/N] ").strip().lower() == "s")

    print("=" * 55)
    print(f"{NAME} - V{VERSION}")
    print("Sistema de Inteligência Artificial Local")
    print("=" * 55)
    print(f"Modelo: {llm.model}")
    print("Digite /help para visualizar os comandos.\n")

    while True:

        try:
            prompt = input("Você > ").strip()

            if not prompt:
                continue

            command = prompt.lower()

            if command == "/exit":
                print("Sistema encerrado.")
                break

            if command == "/help":
                show_help()
                continue

            if command == "/clear":
                llm.clear_memory()
                print("Memória da sessão apagada.\n")
                continue

            if command == "/stats":
                show_stats(llm)
                continue

            if command == "/status":
                print(f"\nVersão: {VERSION}")
                print(f"Modelo: {llm.model}")
                print(
                    f"Mensagens na memória: "
                    f"{len(llm.history)}\n"
                )
                continue

            print("\nMINI SKYNET > ", end="", flush=True)

            for chunk in llm.generate(prompt):
                print(chunk, end="", flush=True)

            print("\n")

        except requests.exceptions.RequestException as error:
            print(f"\nErro de comunicação: {error}\n")

        except (RuntimeError, ValueError) as error:
            print(f"\nErro de processamento: {error}\n")

        except (KeyboardInterrupt, EOFError):
            print("\nSistema encerrado.")
            break


if __name__ == "__main__":
    main()
