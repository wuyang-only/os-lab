# 实验四 内存管理/存储管理/文件系统——简单区块链实现

> 环境：Ubuntu 20.04.6 LTS，Python 3.8.10（标准库 hashlib / json / csv / os）
> 代码：`lab4/simple_blockchain.py`　数据文件：`lab4/blockchain.txt`

## 1. 区块结构

每个区块包含 5 个字段：

| 字段 | 含义 |
| --- | --- |
| index | 区块高度，从 0 开始 |
| timestamp | 生成时间（Unix 时间戳） |
| data | 区块保存的数据 |
| previous_hash | 前一个区块的 SHA-256 哈希 |
| hash | 当前区块的哈希 |

## 2. 哈希计算

把 index、timestamp、data、previous_hash 序列化为按键排序的 JSON，再计算 SHA-256。
`hash` 字段本身不参与计算，否则会形成自引用。

```python
payload = {"index": _, "timestamp": _, "data": _, "previous_hash": _}
block_string = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
hashlib.sha256(block_string).hexdigest()
```

## 3. 区块链类

- `create_block(data)`：取链尾哈希作为 `previous_hash`，生成区块、追加到链并写入文件；
- `load_chain_from_file()`：启动时从 `blockchain.txt` 逐行恢复区块，从而“读取前一个区块的哈希”；
- `validate()`：逐块重算哈希并检查 `previous_hash` 是否等于前一块的 `hash`；
- `print_chain()`：打印各区块的索引、时间、数据、哈希与前驱哈希。

## 4. 文件存储

使用 CSV 格式，一行一个区块，数据字段由 csv 模块自动加引号，避免逗号冲突：

```
0,1795875409.2497663,Genesis Block,16bd8339...,0
1,1795875409.2500982,First block data,838b3411...,16bd8339...
2,1795875409.2501419,Second block data,4fa89de5...,838b3411...
```

## 5. 运行结果

第一次运行（`--reset` 清空文件）：

```bash
$ python3 simple_blockchain.py --reset
Created genesis block
Index: 0 | Time: 1795875409.25 | Data: Genesis Block
  Hash: 16bd8339a7dece3baae0f56903bc6e5ab747c042daf4a17d4016a1500966cf8d
  Prev: 0
...
Validate: True (chain is valid)
After tampering block 1: False (block 1 hash mismatch)
```

第二次运行（从文件加载已有链，再追加两个区块）：

```bash
$ python3 simple_blockchain.py
Loaded 3 block(s) from blockchain.txt
...
Index: 3 | Time: 1795875488.31 | Data: First block data
Index: 4 | Time: 1795875488.31 | Data: Second block data
Validate: True (chain is valid)
```

`wc -l blockchain.txt` 输出 5，说明 5 个区块已持久化；第二次运行新块的前驱哈希
正是文件中第 3 个区块的哈希，链在重启后仍然连续。

## 6. 完整性校验与篡改检测

`validate()` 对每个区块重新计算哈希并与存储值比较。实验中把 1 号区块的 data 改为
`Tampered data`，校验立即返回 `False (block 1 hash mismatch)`，说明任何对历史数据的修改都会
破坏哈希链，后续区块的 `previous_hash` 也随之失效。

## 7. 遇到的问题

| 问题 | 原因 | 解决 |
| --- | --- | --- |
| 文件里出现 `"""Genesis Block"""` | 数据先被 json.dumps 加引号，csv 又转义一次 | 直接写入原始 data，由 csv 负责引号 |
| 参考代码 `create_block(0, "0")` 与定义不一致 | 示例代码参数个数不匹配 | 统一为 `create_block(data)`，创世区块在构造函数中生成 |
| 用 `self.__dict__` 计算哈希会包含 hash 本身 | 自引用导致哈希不可复现 | 显式指定参与计算的 4 个字段 |
| 重启后链不连续 | 只写文件、未读文件 | 启动时从文件恢复整条链 |
