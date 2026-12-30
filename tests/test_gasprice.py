"""Offline tests for the gas-price-rpc Miner's chain resolution (providers/services/gasprice.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.services import gasprice as G  # noqa: E402


class ChainNames(unittest.TestCase):
    def test_common_names(self):
        for text, want in (("ethereum", "ethereum"), ("Ethereum Mainnet", "ethereum"), ("eth", "ethereum"),
                           ("Binance Smart Chain", "bsc"), ("Arbitrum One", "arbitrum"), ("OP Mainnet", "optimism"),
                           ("Polygon PoS", "polygon"), ("8453", "base"), ("eip155:137", "polygon")):
            self.assertEqual(G.chain({"chain": text}), want, text)

    def test_monad_mainnet_is_read(self):
        for text in ("monad", "Monad", "Monad mainnet", "143", "eip155:143"):
            self.assertEqual(G.chain({"chain": text}), "monad", text)
        self.assertEqual(G.chain({"chain": "monad testnet"}), "monad-testnet")
        self.assertEqual(G.chain({"chain": "10143"}), "monad-testnet")
        self.assertEqual(len(G.CHAINS["monad"][1]), 2)   # two nodes, two operators

    def test_other_networks_stay_unknown(self):
        for text in ("holesky", "Ethereum Holesky", "zkSync Lite", "BNB Greenfield", "99999"):
            self.assertIsNone(G.chain({"chain": text}), text)


if __name__ == "__main__":
    unittest.main()
