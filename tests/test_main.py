"""单实例锁测试 (Windows 走命名互斥体, 其他平台走 flock)."""
from __future__ import annotations

from app import main


def test_single_instance_lock_acquire_and_release() -> None:
    main._release_single_instance()
    try:
        assert main._acquire_single_instance() is True
        # 锁仍被本进程持有, 第二次获取必须失败
        assert main._acquire_single_instance() is False
    finally:
        main._release_single_instance()

    # 释放后可重新获取
    assert main._acquire_single_instance() is True
    main._release_single_instance()
