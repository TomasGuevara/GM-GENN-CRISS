import subprocess
import tempfile
import json
from pathlib import Path


class AlloyConnection:

    def __init__(self, alloy_path: str):
        self.alloy_path = Path(alloy_path).expanduser()

    def execute(self, alloy_model: str, command: str) -> str:

        with tempfile.TemporaryDirectory() as temp_dir:

            temp_path = Path(temp_dir)

            model_path = temp_path / "model.als"
            output_path = temp_path / "alloy_output"

            output_path.mkdir()

            model_content = alloy_model + "\n\n" + command

            model_path.write_text(
                model_content,
                encoding="utf-8"
            )

            alloy_command = [
                str(self.alloy_path),
                "exec",
                "-q",
                "-f",
                "-c",
                "0",
                "-t",
                "json",
                "-o",
                str(output_path),
                str(model_path)
            ]

            result = subprocess.run(
                alloy_command,
                capture_output=True,
                text=True
            )

            receipt_path = output_path / "receipt.json"

            if not receipt_path.exists():
                print("Archivos generados:")

                for path in temp_path.rglob("*"):
                    print(path)

                raise RuntimeError(
                    f"Alloy no generó receipt.json.\n"
                    f"Return code: {result.returncode}\n"
                    f"stdout: {result.stdout}\n"
                    f"stderr: {result.stderr}"
                )

            with receipt_path.open(encoding="utf-8") as file:
                receipt = json.load(file)

            # Como ejecutamos el comando con -c 0,
            # analizamos el primer comando del receipt.
            commands = receipt.get("commands", {})

            if not commands:
                raise RuntimeError(
                    "El receipt no contiene resultados de comandos"
                )

            command_result = next(iter(commands.values()))

            solutions = command_result.get("solution", [])

            # Si alguna solución contiene instancias,
            # el comando es SAT.
            for solution in solutions:
                instances = solution.get("instances", [])

                if instances:
                    return "SAT"

            return "UNSAT"

