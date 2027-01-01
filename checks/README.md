# 如何验证 · Checks

[首页](../README.md) · [维护规范](../CONTRIBUTING.md) · [检查器](../conformance.py) · [形式化验证](../FORMAL.md)

从协议仓根目录运行。自测与独立实现的对读分别报告。

```sh
python3 -B reference.py --check
python3 -B conformance.py --lint
python3 -B -m unittest discover -s .
python3 -B -m unittest checks.test_use2
```

第一条检查生成物，第二条检查基础材料。完整测试还覆盖目录、反例及可选扩展。安装 `jsonschema` 后一并验证 Draft 2020-12。最后一条演示如何只跑一个主题。`checks/__init__.py` 保证从仓库根自动发现这些测试。

新增检查模块直接放在 `checks/test_<topic>.py`。不要将测试藏在未参与发现的子目录。需要限定发现目录时，在协议根使用 `python3 -B -m unittest discover -s checks -t .`。保留 `-t .` 让 Python 以包名导入测试。从框架根可直接用 `python3 -B -m unittest discover -s protocol`。

验证另一个实现时，将下面的路径换成离线适配器。第一条逐行比较基础轨迹，第二条检查 Use 2，第三条示范有独立读取器的专题。

```sh
python3 -B conformance.py -- ./my-adapter
python3 -B conformance.py --use2 -- ./my-use2-reader
python3 -B checks/test_identification.py -- ./my-identification-reader
```

`python3 -B reference.py --topic identification-v1` 可查对应材料。保留版本、原始行、预期值和首个差异。真实设备上的时钟、连续保护和退出仍须另行验证。
