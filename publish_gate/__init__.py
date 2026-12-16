"""publish-gate：多平台发布素材规格与门禁校验。

规则与 publish.json schema 借鉴 mdldm-maitian，但不引入它的守护进程、
Chrome 插件和 CDP 依赖——这里只做「发出去之前的那一道闸」。
"""

__version__ = "0.1.0"
