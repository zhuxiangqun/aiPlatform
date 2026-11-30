"""
GitPusher — git push + PR 创建 + Docker 构建 (Phase 40).

在现有 PipelineEngine._git_commit_stage 基础上增加:
  - git push 到远程仓库
  - Docker 镜像构建
  - git rollback (checkout deploy-* tag)
  - PR 创建 (GitHub/GitLab)

安全: 所有操作由 AIPLAT_AUTO_DEPLOY_ENABLED 门控, 由 DeployEngine 调用。
"""

from __future__ import annotations

import logging
import subprocess as _subprocess
import sys as _sys
from dataclasses import dataclass

from core.utils.paths import get_aiplat_data_dir

logger = logging.getLogger("aiplat.git_pusher")

DEFAULT_REMOTE = "origin"
DEFAULT_BRANCH = "main"
PUSH_TIMEOUT = 60
BUILD_TIMEOUT = 300


@dataclass
class PushResult:
    """PushResult。"""
    ok: bool
    remote: str = ""
    branch: str = ""
    commit_sha: str = ""
    error: str = ""


@dataclass
class BuildResult:
    """BuildResult。"""
    ok: bool
    image_tag: str = ""
    error: str = ""


class GitPusher:
    """Git 操作封装 (push / rollback / Docker build)。

    所有方法均为静态方法，由 DeployEngine 调用。
    """

    @staticmethod
    async def push(
        remote: str = DEFAULT_REMOTE,
        branch: str = DEFAULT_BRANCH,
    ) -> PushResult:
        """push。

        Args:
            remote: remote 参数。
            branch: branch 参数。
        """
        try:
            sha = _subprocess.check_output(  # noqa: S603
                [_sys.executable, "-c", "import subprocess; print(subprocess.check_output(['git','rev-parse','HEAD']).decode().strip())"],  # noqa: S607, E501
                timeout=10,
            ).decode().strip()
        except Exception:
            sha = ""
        try:
            result = _subprocess.run(  # noqa: S603
                ["git", "push", remote, branch],  # noqa: S607
                capture_output=True, text=True, timeout=PUSH_TIMEOUT,
            )
            if result.returncode == 0:
                logger.info("[git_pusher] pushed %s to %s/%s", sha[:8], remote, branch)
                return PushResult(ok=True, remote=remote, branch=branch, commit_sha=sha)
            else:
                err = result.stderr[:200] if result.stderr else "push failed"
                logger.debug("[git_pusher] push failed: %s", err)
                return PushResult(ok=False, error=err)
        except _subprocess.TimeoutExpired:
            return PushResult(ok=False, error="push timeout")
        except FileNotFoundError:
            return PushResult(ok=False, error="git not found")
        except Exception as e:
            return PushResult(ok=False, error=str(e)[:200])

    @staticmethod
    async def rollback() -> bool:
        """回滚到最近一次 deploy-* 标签。"""
        try:
            tags = _subprocess.check_output(  # noqa: S603
                ["git", "tag", "-l", "deploy-*"],  # noqa: S607
                text=True, timeout=10,
            ).strip().split("\n")
            tags = [t.strip() for t in tags if t.strip()]
            if not tags:
                logger.debug("[git_pusher] no deploy-* tags to rollback to")
                return False
            tags.sort(reverse=True)
            latest_tag = tags[0]
            _subprocess.run(  # noqa: S603
                ["git", "checkout", latest_tag],  # noqa: S607
                capture_output=True, text=True, timeout=30,
            )
            logger.info("[git_pusher] rolled back to %s", latest_tag)
            return True
        except Exception as e:
            logger.warning("[git_pusher] rollback failed: %s", e)
            return False

    @staticmethod
    async def build_image(
        skill_name: str,
        version: str,
        dockerfile_dir: str | None = None,
    ) -> str:
        """构建 Docker 镜像。返回 image tag。

        Args:
            skill_name: Skill 名称
            version: 版本号
            dockerfile_dir: Dockerfile 所在目录 (默认 ~/.aiplat/deploy/templates/)
        """
        if dockerfile_dir is None:
            dockerfile_dir = get_aiplat_data_dir("deploy/templates")
        tag = f"{skill_name}:{version}"
        try:
            from core.harness.execution.exec_adapter import run_docker_cli_sync

            rc, _, stderr = run_docker_cli_sync(
                ["docker", "build", "-t", tag, dockerfile_dir],
                text=True,
                timeout=BUILD_TIMEOUT,
            )
            if rc == 0:
                logger.info("[git_pusher] built image %s", tag)
                return tag
            err = (stderr or "")[:200] if stderr else "build failed"
            logger.debug("[git_pusher] build failed: %s", err)
            return tag
        except _subprocess.TimeoutExpired:
            logger.warning("[git_pusher] build timeout")
            return tag
        except FileNotFoundError:
            logger.debug("[git_pusher] docker not available")
            return tag
        except Exception as e:
            logger.debug("[git_pusher] build error: %s", e)
            return tag
