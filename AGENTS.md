# AGENTS.md

This is an empty repository initialized for an OpenCode agent project.

## Project Status

- No code yet - starts from a blank repository
- Remote origin: `https://github.com/hs3434/opencode-agent.git`

## Adding Code

When adding code, create this file first:
- `README.md` - project overview and quickstart
- Build/test config files (package.json, Cargo.toml, pyproject.toml, etc.)
- `opencode.json` - OpenCode-specific config if needed

## 开发规范
1. 所有模块和接口都必须写单元测试
3. 如果有必要请完善api文档
4. 更新代码时需检查测试和文档是否需要同步更新
5. 修复问题时，和修改功能时，如果有必要请添加或修改单元测试

## Commands to add

Once code exists, document here:
- How to build/run
- How to test
- Lint/typecheck commands
- Any monorepo structure or special tooling

---

Keep this file updated with hard-earned context specific to this project. Remove generic advice. Prioritize exact commands and architecture facts that would otherwise require reading multiple files to discover.