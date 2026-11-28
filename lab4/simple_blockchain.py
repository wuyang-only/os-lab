#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""实验四：基于 Linux 的简单区块链实现。

- Block：index、timestamp、data、previous_hash、hash
- Blockchain：创建区块、写入文件、从文件恢复、校验完整性
- 运行方式：
    python3 simple_blockchain.py --reset   # 清空文件，重新生成创世区块和 2 个区块
    python3 simple_blockchain.py           # 从文件加载已有链，继续追加 2 个区块
"""
import csv
import hashlib
import json
import os
import sys
import time

DATA_FILE = "blockchain.txt"


class Block:
    def __init__(self, index, previous_hash, data, timestamp=None, block_hash=None):
        self.index = index
        self.timestamp = timestamp if timestamp is not None else time.time()
        self.data = data
        self.previous_hash = previous_hash
        self.hash = block_hash if block_hash is not None else self.calculate_hash()

    def calculate_hash(self):
        """对区块头做 SHA-256，hash 字段本身不参与计算。"""
        payload = {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
        }
        block_string = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(block_string).hexdigest()

    def to_row(self):
        return [self.index, self.timestamp, self.data, self.hash, self.previous_hash]


class Blockchain:
    def __init__(self, filename=DATA_FILE):
        self.filename = filename
        self.chain = []
        if os.path.exists(filename) and os.path.getsize(filename) > 0:
            self.load_chain_from_file()
        if not self.chain:
            self.create_block("Genesis Block")

    def last_hash(self):
        return self.chain[-1].hash if self.chain else "0"

    def create_block(self, data):
        block = Block(len(self.chain), self.last_hash(), data)
        self.chain.append(block)
        self.save_block_to_file(block)
        return block

    def save_block_to_file(self, block):
        with open(self.filename, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(block.to_row())

    def load_chain_from_file(self):
        with open(self.filename, newline="", encoding="utf-8") as f:
            for row in csv.reader(f):
                if len(row) != 5:
                    continue
                index, timestamp, data, block_hash, previous_hash = row
                self.chain.append(Block(int(index), previous_hash, data,
                                        float(timestamp), block_hash))

    def validate(self):
        for i, block in enumerate(self.chain):
            if block.hash != block.calculate_hash():
                return False, "block %d hash mismatch" % i
            if i > 0 and block.previous_hash != self.chain[i - 1].hash:
                return False, "block %d previous_hash mismatch" % i
        return True, "chain is valid"

    def print_chain(self):
        for b in self.chain:
            print("Index: %d | Time: %.2f | Data: %s\n  Hash: %s\n  Prev: %s"
                  % (b.index, b.timestamp, b.data, b.hash, b.previous_hash))


def main():
    if "--reset" in sys.argv and os.path.exists(DATA_FILE):
        os.remove(DATA_FILE)
        print("[reset] removed old %s" % DATA_FILE)

    existed = os.path.exists(DATA_FILE) and os.path.getsize(DATA_FILE) > 0
    bc = Blockchain()
    if existed:
        print("Loaded %d block(s) from %s" % (len(bc.chain), DATA_FILE))
    else:
        print("Created genesis block")

    bc.create_block("First block data")
    bc.create_block("Second block data")
    print("\n===== blockchain =====")
    bc.print_chain()

    ok, msg = bc.validate()
    print("\nValidate: %s (%s)" % (ok, msg))

    bc.chain[1].data = "Tampered data"
    ok, msg = bc.validate()
    print("After tampering block 1: %s (%s)" % (ok, msg))
    bc.chain[1].data = "First block data"


if __name__ == "__main__":
    main()
