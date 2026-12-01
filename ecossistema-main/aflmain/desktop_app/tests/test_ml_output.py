import unittest
from decimal import Decimal
from pathlib import Path
import sys

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from ml_output import parse_brazilian_price, parse_results


class MercadoLivreOutputTests(unittest.TestCase):
    def test_parses_multiple_products_and_centavos(self):
        output = (
            "1. Fone Bluetooth\nPreço: R$ 1.199,90\nLink: https://www.mercadolivre.com.br/p/MLB123\n"
            "--------------------------------------------------\n"
            "2. Teclado Mecânico\nPreço: R$ 299,00\nLink: https://produto.mercadolivre.com.br/MLB456\n"
        )
        self.assertEqual(
            parse_results(output),
            [
                ("Fone Bluetooth", Decimal("1199.90"), "https://www.mercadolivre.com.br/p/MLB123"),
                ("Teclado Mecânico", Decimal("299.00"), "https://produto.mercadolivre.com.br/MLB456"),
            ],
        )

    def test_parse_brazilian_price(self):
        self.assertEqual(parse_brazilian_price("R$ 2.345,67"), Decimal("2345.67"))
        self.assertEqual(parse_brazilian_price("R$ 199"), Decimal("199.00"))
        self.assertIsNone(parse_brazilian_price("Preço indisponível"))

    def test_ignores_missing_or_invalid_links(self):
        output = "1. Produto sem link\nPreço: R$ 10\nLink: #\n"
        self.assertEqual(parse_results(output), [])


if __name__ == "__main__":
    unittest.main()
