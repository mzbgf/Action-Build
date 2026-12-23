# OnePlus 11 每周构建调度

`schedule` 独立维护定时任务和 `state/kernel-map.json`。真正的构建在 `BakaSU` 和 `FinaSU` 各自的分支执行。默认分支的同名构建文件只提供手动派发入口，不在这里编译。

- `Weekly Kernel Update`：每周一北京时间 02:00 计划触发。手动默认真编译；勾选 `dry_run` 仍会尝试同步和更新映射表，但不会派发、发布。
- `probe`：选择 `probe` 分支做无编译派发与取包测试；选择 `schedule` 保留旧版独立探测。
- 只有查表命中、两次派发均确认成功、两边附件都收到时才进入 Release 步骤。回落构建只在子任务保留产物。查表按 SUBLEVEL，并不证明源码提交完全相同。
- 同步失败沿用现存分支，报告显示同步异常。GitHub 内置令牌可能无法同步包含工作流变更的提交。

上游构建项目：[Numbersf/Action-Build](https://github.com/Numbersf/Action-Build)。保留其许可与清理工作流及所用脚本。
