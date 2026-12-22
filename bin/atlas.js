#!/usr/bin/env node
const { spawnSync } = require('child_process');
const path = require('path');
const fs = require('fs');
const readline = require('readline');

const {
  IS_WIN,
  resolvePython,
  normalizeBashArgs,
} = require('./platform.js');

const PKG_ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const command = args[0] || 'help';

function printHelp() {
  console.log(`
Atlas — 践行 Project Harness 的全流程 AI 编程工作流治理引擎

用法:
  atlas <command> [options]

核心日常命令:
  init      一键初始化并装配 Atlas 工作流到当前项目（或指定目录）
  check     运行项目级资产与门禁全套检查（并给出当前阶段与下一步引导）
  workflow  自建全流程执行层调度（requirement / plan / migrate-legacy / dispatch / context / verify / finish / status / archive / run）
  defer     通用后置项账本：add / list / close / drop / report / scan
  change    需求变更/缺陷 canonical 落点、自动 diff 回推台账与反向查询
  bug       change 的缺陷兼容别名
  review    实例⑤实现代码独立审查一键编排（preview → CLI review → scope → convert → validate → closure）
  console   启动本地 E2E 用例评审控制台 (http://127.0.0.1:4190)
  update    安全刷新当前项目中的 .atlas/ 工程线束与平台 Skills 至最新版本
  upgrade   自动拉取 npm 最新全局包升级全局 Atlas CLI

多仓与迁移命令:
  solution  多仓方案层：init / adopt / status / check / lock / requirement / task（Phase 1 仅 federated）
  migrate   迁移旧工具文档为代码事实代际；migrate facts 迁移旧产品事实目录（预览/--apply）
  e2e       一次性人工登录入口：atlas e2e login（写出 .atlas-auth/state.json）

高阶治理与维护者工具:
  incident  故障案例生命周期：open / event / link / close / check
  docs      显式通用文档治理：list / check / touch
  topology  静态 Runtime Topology：refresh / check / rollback
  contracts 语义契约：check / --write 投影 observed 与 graph
  receipt   校验 workflow 完成凭据与 staged tree 重建
  classify  校验外部分类输出并按冻结阈值落类/弃权
  calibrate 以 calibration 选阈值、held-out 只评测
  metrics   只读治理指标与来源摘要
  trace     只读聚合查询 RFC/REVIEW/ANALYSIS/D/M/#issue/commit/unit 的提案、提交与运行事件（Atlas 源仓自管理）
  eval      消融、跨仓宿主与召回 campaign 跑分器（run/host/campaign 出 ledger；gate 回归判定）
  report    将流水线设计冲突或缺陷自感知上报至云端设计池

基础命令:
  version   查看当前版本
  help      查看帮助信息

常用示例:
  atlas init                  # 在当前项目初始化装配
  atlas init --target /path   # 在指定项目初始化装配
  atlas init --assets-root docs  # 首次装配指定项目级资产根（默认 product）
  atlas init --profile=audit --dry-run  # 体检档：只展开旗标、不写盘
  atlas check --fast          # 运行快速门禁体检（并提示当前阶段与下一步）
  atlas workflow requirement --slug req-001 --text "需求说明"
  atlas workflow plan --unit REQ-001 --requirement product/requirements/req-001
  atlas update                # 刷新当前项目的工程线束与资产
  atlas update --dry-run      # 预览项目更新改动
  atlas upgrade               # 升级全局 CLI 至最新发布版
  atlas upgrade --tag beta    # 升级全局 CLI 至指定的 tag
  atlas migrate --test-command "python3 -m pytest -q"  # 真跑测试并发布迁移代际
  atlas migrate --rollback    # 只恢复上一代 manifest 指针
  atlas migrate facts         # 预览旧 product/prd/ → product/facts/（--apply 才写入）
  atlas solution init --name demo --member web=web --member api=api
  atlas solution adopt        # 自动识别成员仓并生成 federated 清单
  atlas solution check        # 只读检查清单 / 守卫 / 契约锁
  atlas solution check --fix-acs [--apply]  # 悬空 AC 引用：dry-run 列出 / 行级保字节写回
  atlas solution check --allow-dangling-acs # 临时宽限（仅 A 类；0.4.0 移除 / 最迟 2026-12-31）
  atlas solution lock --update
  atlas solution migrate --to 2             # 清单 v1 → v2（只补缺；不自动 lock）
  atlas solution requirement create --id REQ-001 --text "父需求" --member web=@slice.md --apply
  atlas solution task create --requirement REQ-001 --apply  # 父级需求 → 成员任务卡（旧卡 migrate）
  atlas solution task status --requirement REQ-001
  atlas review --unit <ID> --from main --to HEAD  # 实例⑤独立审查一键走全
  atlas eval run --cases cases.json --base <sha> --candidate <sha>  # 同仓消融对照跑分
  atlas eval host --cases cases.json --harness-base <ref> --harness-cand WORKTREE  # 跨仓宿主对照
  atlas console               # 启动可视化 E2E 评审控制台
  atlas report --title "..."  # 上报流水线设计缺陷或规则冲突
`);
}

/**
 * 装配单源 = install.py（Python 3.10+，RFC-20261103-04 第 4 步）；bash 只经薄 wrapper
 * 到达它。Windows 原生 PowerShell/CMD 只要装了 Python 即可运行——Git Bash / WSL2
 * 不再是必要条件（`resolvePython` 按 py -3 / 真实 python 路径探测，版本校验 3.10+）。
 */
/** 统一 Python 入口：win32 `py -3`/真实 python，POSIX python3/版本化兜底——校验 3.10+。 */
function requirePython() {
  const py = resolvePython();
  if (py) return py;
  if ((process.env.ATLAS_PYTHON || '').trim()) {
    // 显式覆盖给了但不可用：不回退，点名变量（与 install.sh 同口径）。
    console.error(`\n[Atlas] 错误: ATLAS_PYTHON 指向的解释器不可用或低于 Python 3.10：${process.env.ATLAS_PYTHON}`);
    console.error('        修正该变量，或取消它让 Atlas 自动探测。\n');
    process.exit(2);
  }
  console.error('\n[Atlas] 错误: 未找到可用的 Python 3.10+（python3 / python / python3.15…python3.10 / py -3）。');
  console.error('        POSIX 请确认 `python3 --version`，或安装 python3.10+（如 python3.12）并加入 PATH；');
  console.error('        也可设 `ATLAS_PYTHON=<解释器完整路径>` 直接指定；');
  console.error('        Windows 请安装 Python 3.10+ 并确认 `python --version` 可用。\n');
  process.exit(2);
}

function runPython(scriptArgs, opts = {}) {
  const py = requirePython();
  return spawnSync(py.cmd, [...py.args, ...scriptArgs], { env: process.env, ...opts });
}

function hasAutoChangeMarker(file) {
  try {
    return fs.readFileSync(file, 'utf8').includes('ATLAS_CHANGE_AUTO_V1');
  } catch (_) {
    return false;
  }
}

function hasAutoChangeKernel(targetDir) {
  const atlasDir = path.join(targetDir, '.atlas');
  return hasAutoChangeMarker(path.join(atlasDir, 'scripts', 'atlas_change.py'))
    && hasAutoChangeMarker(path.join(atlasDir, 'scripts', 'atlas_bug.py'))
    && hasAutoChangeMarker(path.join(atlasDir, '_support', 'bug_backflow.py'))
    && hasAutoChangeMarker(path.join(atlasDir, '_support', 'bug_record.py'));
}

function hasAutoChangeBundle(targetDir) {
  return hasAutoChangeKernel(targetDir)
    && hasAutoChangeMarker(path.join(targetDir, '.atlas', 'scripts', 'atlas_workflow.py'))
    && hasAutoChangeMarker(path.join(targetDir, '.atlas', 'scripts', 'atlas_review.py'));
}

function runInstaller(argv, extraEnv = {}) {
  const installPy = path.join(PKG_ROOT, 'install.py');
  if (!fs.existsSync(installPy)) {
    console.error('\n[Atlas] 错误: 源包缺少 install.py（装配单源），无法继续装配。\n');
    process.exit(2);
  }
  const py = requirePython();
  const env = { ...process.env, PYTHONUTF8: '1', ...extraEnv };
  // Windows 反斜杠路径会被下游当转义符，统一转 /（install.py 与叶子脚本都接受 /）。
  const script = IS_WIN ? installPy.replace(/\\/g, '/') : installPy;
  const res = spawnSync(py.cmd, [...py.args, script, ...normalizeBashArgs(argv)], {
    stdio: 'inherit',
    env,
  });
  if (res.error) {
    console.error(`\n[Atlas] 错误: 启动装配器失败: ${res.error.message}\n`);
    process.exit(1);
  }
  return res;
}
/** spawnSync 失败（status = null）不能被 `|| 0` 洗成成功退出。 */
function exitWithResult(res, tool) {
  if (res.error) {
    console.error(`[Atlas] 错误: 无法启动 ${tool}: ${res.error.message}`);
    process.exit(1);
  }
  process.exit(typeof res.status === 'number' ? res.status : 1);
}

/**
 * 从正在运行的安装路径反推 npm 全局 prefix。
 * POSIX: `<prefix>/lib/node_modules/<pkg>`；Windows: `<prefix>/node_modules/<pkg>`。
 * 源码树（不在 node_modules 下）返回 null。
 */
function installPrefixFrom(pkgRoot) {
  const marker = `${path.sep}node_modules${path.sep}`;
  const idx = pkgRoot.lastIndexOf(marker);
  if (idx < 0) return null;
  const parts = pkgRoot.slice(0, idx).split(path.sep);
  if (parts[parts.length - 1] === 'lib') parts.pop();
  const prefix = parts.join(path.sep);
  return prefix || path.sep;
}

function npmGlobalPrefix(npmCmd) {
  const res = spawnSync(npmCmd, ['config', 'get', 'prefix'], {
    encoding: 'utf8',
    env: process.env,
  });
  if (res.status !== 0 || !res.stdout) return null;
  const out = res.stdout.trim();
  return out || null;
}

function samePath(a, b) {
  try {
    return fs.realpathSync(a) === fs.realpathSync(b);
  } catch (_) {
    return path.resolve(a) === path.resolve(b);
  }
}

function isWritableDir(dir) {
  try {
    fs.accessSync(dir, fs.constants.W_OK);
    return true;
  } catch (_) {
    return false;
  }
}

switch (command) {
  case 'init': {
    const passthroughArgs = args.slice(1);

    // 如果没有指定 --target，默认使用当前工作目录
    let hasTarget = false;
    let targetDir = process.cwd();
    for (let i = 0; i < passthroughArgs.length; i++) {
      if (passthroughArgs[i] === '--target' && passthroughArgs[i + 1]) {
        targetDir = path.resolve(passthroughArgs[i + 1]);
        hasTarget = true;
        break;
      }
    }

    const hasAssetsRoot = passthroughArgs.includes('--assets-root');
    const hasDryRun = passthroughArgs.includes('--dry-run');
    // --profile 是旗标宏（audit/adopt/strict）：由 install.py 展开；JS 侧不得抢先
    // 做交互式询问，否则 --profile=audit 仍会阻塞 TTY。
    const hasProfile = passthroughArgs.some(
      (a) => a === '--profile' || a.startsWith('--profile='));
    const hasConfig = fs.existsSync(path.join(targetDir, 'atlas.config.yaml'));
    // 只用于提问/引导：`.atlas` 里只有 runs/ 视同未装配（M333），
    // 覆盖保护仍由 install.py 的 atlas_has_project_content 承担。
    let hasAtlas = false;
    try {
      hasAtlas = fs.readdirSync(path.join(targetDir, '.atlas'))
        .some((name) => name !== 'runs');
    } catch (err) {
      hasAtlas = false;
    }
    const shouldPrompt = !hasAssetsRoot && !hasConfig && !hasAtlas
      && !hasDryRun && !hasProfile
      && process.stdin.isTTY && process.stdout.isTTY;

    // 先 fail-closed：没有 Python 3.10+ 就别让用户答完资产根才发现装不了。
    requirePython();

    function runInstall(extraArgs) {
      const baseArgs = hasTarget ? passthroughArgs : ['--target', targetDir, ...passthroughArgs];
      const finalArgs = [...baseArgs, ...extraArgs];

      const res = runInstaller(finalArgs);
      exitWithResult(res, 'python');
    }

    if (shouldPrompt) {
      const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
      rl.question(
        '\nAtlas 项目级资产根目录（产品事实 / E2E / ADR 等）[product]: ',
        (answer) => {
          rl.close();
          const value = (answer || '').trim() || 'product';
          const validation = runPython(
            [path.join(PKG_ROOT, '_support', 'layout.py'),
             '--root', targetDir, '--validate-value', 'assets_root', value],
            { encoding: 'utf8' },
          );
          if (validation.status !== 0) {
            console.error('[Atlas] 无效资产根：' + (validation.stderr || '').trim());
            process.exit(2);
          }
          console.log('[Atlas] 资产根 = ' + value
            + '（Atlas 资产会放在此目录；已有文件不会被覆盖）');
          runInstall(['--assets-root', value]);
        },
      );
      break;
    }

    runInstall([]);
    break;
  }

  case 'update': {
    const passthroughArgs = args.slice(1);

    if (passthroughArgs.includes('-h') || passthroughArgs.includes('--help')) {
      console.log(`
Atlas update — 安全刷新当前项目中的 .atlas/ 工程线束与平台 Skills 至最新版本

用法:
  atlas update [options]

选项:
  --target <dir>    指定目标项目目录（默认为当前工作目录）
  --dry-run         仅预览将要刷新的文件与改动，不实际写入
  --no-skill        跳过 Skills 瘦桩刷新
  --no-wiring       跳过项目接线刷新
  -h, --help        查看帮助信息

说明:
  atlas update 会安全刷新当前项目中的 .atlas/ 契约、校验器、模板、脚本以及各平台
  Skills 瘦桩，并重新对账生成 .atlas/VERSION 装配版本戳。
  项目原有的业务资产（默认资产根下的 stack-profile.yaml、e2e/cases/ 等）将严格保留。
`);
      process.exit(0);
    }

    let hasTarget = false;
    let targetDir = process.cwd();
    for (let i = 0; i < passthroughArgs.length; i++) {
      if (passthroughArgs[i] === '--target' && passthroughArgs[i + 1]) {
        targetDir = path.resolve(passthroughArgs[i + 1]);
        hasTarget = true;
        break;
      }
    }

    const atlasDir = path.join(targetDir, '.atlas');
    if (!fs.existsSync(atlasDir)) {
      console.error(`\n[Atlas] 错误: 目标项目尚未装配 Atlas（未检测到 ${atlasDir}）。`);
      console.error(`        如需首次初始化装配项目，请运行: atlas init\n`);
      process.exit(1);
    }

    const pkg = require(path.join(PKG_ROOT, 'package.json'));
    const versionFile = path.join(atlasDir, 'VERSION');

    console.log(`\n[Atlas Update] 开始刷新目标项目工程线束与资产...`);
    console.log(`  目标项目 : ${targetDir}`);
    console.log(`  CLI 源包 : ${pkg.name} v${pkg.version}`);
    if (fs.existsSync(versionFile)) {
      try {
        const curVer = fs.readFileSync(versionFile, 'utf8').trim();
        console.log(`  现有装配 : ${curVer}`);
      } catch (_) {}
    }
    console.log('');

    const finalArgs = hasTarget ? passthroughArgs : ['--target', targetDir, ...passthroughArgs];

    const res = runInstaller(['--update', ...finalArgs], { ATLAS_ALLOW_OVERWRITE: '1' });

    if (res.status === 0) {
      console.log(`\n[Atlas Update] ✅ 项目工程线束与资产已成功刷新至 v${pkg.version}！\n`);
    } else {
      console.error(`\n[Atlas Update] ❌ 项目更新未完成 (退出码: ${res.status})。\n`);
    }

    exitWithResult(res, 'python');
    break;
  }

  case 'upgrade': {
    const passthroughArgs = args.slice(1);
    let tag = 'latest';
    let isDryRun = false;

    for (let i = 0; i < passthroughArgs.length; i++) {
      if (passthroughArgs[i] === '-h' || passthroughArgs[i] === '--help') {
        console.log(`
Atlas upgrade — 自动拉取 npm 最新全局包升级全局 Atlas CLI

用法:
  atlas upgrade [options]

选项:
  --tag <tag>   指定发布的 npm dist-tag（默认: latest，可选: beta 等）
  --dry-run     仅预览升级安装命令，不实际执行
  -h, --help    查看帮助信息

说明:
  atlas upgrade 默认升级"当前正在运行的那份"安装（按它所在的 npm prefix 安装），
  不会因为机器上另有一份全局包就去改系统目录；不会建议或要求 sudo。
  升级成功后，可进入项目目录运行 atlas update 刷新项目内的工程线束与模板。
`);
        process.exit(0);
      }
      if (passthroughArgs[i] === '--tag' && passthroughArgs[i + 1]) {
        tag = passthroughArgs[i + 1];
        i++;
      } else if (passthroughArgs[i] === '--dry-run') {
        isDryRun = true;
      }
    }

    const pkg = require(path.join(PKG_ROOT, 'package.json'));
    const targetPkg = `${pkg.name}@${tag}`;
    const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm';

    // 目标 prefix 以「正在运行的这份」为准；npm 默认 prefix 只用于诊断，
    // 避免机器上有两份安装时把包装到另一份（常见是 root 所有的 /usr/local）。
    const ownPrefix = installPrefixFrom(PKG_ROOT);
    const npmPrefix = npmGlobalPrefix(npmCmd);

    console.log(`\n[Atlas Upgrade] 准备升级全局 CLI (${pkg.name})...`);
    console.log(`  当前版本 : v${pkg.version}`);
    console.log(`  目标包   : ${targetPkg}`);
    console.log(`  安装路径 : ${PKG_ROOT}`);
    if (ownPrefix) {
      console.log(`  生效 prefix: ${ownPrefix}`);
      if (npmPrefix && !samePath(npmPrefix, ownPrefix)) {
        console.log(`  注意: npm 默认 prefix 是 ${npmPrefix}，与正在运行的这份不一致（可能有两份安装）。`);
        console.log(`  本次只升级正在运行的那份，不动 ${npmPrefix}。`);
      }
    } else {
      console.log(`  注意: 当前运行的是源码树而非 npm 全局安装；将按 npm 默认 prefix`
        + `${npmPrefix ? `（${npmPrefix}）` : ''}安装，可能新增一份。`);
    }

    const installArgs = ['install', '-g'];
    if (ownPrefix) {
      const modulesDir = path.dirname(PKG_ROOT);
      if (!isWritableDir(modulesDir)) {
        console.error(`\n[Atlas Upgrade] ❌ 目标目录不可写: ${modulesDir}`);
        console.error(`  不要用 sudo：那会把包装进系统目录，和当前运行的这份形成两份安装。`);
        console.error(`  可选处置：`);
        console.error(`    1) 若用 nvm/fnm 管理 node，重装后直接执行: ${npmCmd} install -g ${targetPkg}`);
        console.error(`    2) 改用用户级 prefix: npm config set prefix ~/.npm-global，`
          + `并把 ~/.npm-global/bin 加入 PATH 后重装`);
        console.error(`    3) 若这份由 install.sh 安装，改用 install.sh 更新\n`);
        process.exit(2);
      }
      installArgs.push('--prefix', ownPrefix);
    }
    installArgs.push(targetPkg);

    if (isDryRun) {
      console.log(`  [dry-run] 将执行命令: ${npmCmd} ${installArgs.join(' ')}\n`);
      process.exit(0);
    }

    console.log(`  正在执行: ${npmCmd} ${installArgs.join(' ')} ...\n`);
    const res = spawnSync(npmCmd, installArgs, {
      stdio: 'inherit',
      env: process.env,
    });

    if (res.status === 0) {
      console.log(`\n[Atlas Upgrade] ✅ 全局 Atlas CLI 已成功升级！`);
      console.log(`提示: 如需将现有项目中的 .atlas/ 工程线束刷新至最新版，请进入项目目录执行:`);
      console.log(`      atlas update\n`);
    } else {
      console.error(`\n[Atlas Upgrade] ❌ 升级失败 (退出码: ${res.status})。`);
      console.error(`常见原因与排查建议:`);
      console.error(`  1. 权限不足: 不要用 sudo（会装到系统目录、与当前运行的那份并存）；`
        + `改用用户级 prefix（npm config set prefix ~/.npm-global）或 nvm/fnm 后重试`);
      console.error(`  2. 网络或代理问题: 请检查 npm 源或网络代理设置（如 http_proxy）\n`);
    }

    exitWithResult(res, npmCmd);
    break;
  }

  case 'check': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_check.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_check.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;

    // 装配副本新鲜度握手（RFC-20261129-01 P1）：.atlas/ 门册随装配定格，只有本文件
    // （CLI 前端）保证随 npm 升级为新——副本与包版本错位时在此出声，早于任何门行。
    // 读不到/解析失败一律静默放行（握手不阻断检查本身）。
    try {
      const assembledPkgPath = path.join(targetDir, '.atlas', 'package.json');
      const cliPkgPath = path.join(PKG_ROOT, 'package.json');
      if (fs.existsSync(assembledPkgPath) && fs.existsSync(cliPkgPath)) {
        const assembledVersion = JSON.parse(fs.readFileSync(assembledPkgPath, 'utf8')).version;
        const cliVersion = JSON.parse(fs.readFileSync(cliPkgPath, 'utf8')).version;
        if (assembledVersion && cliVersion && assembledVersion !== cliVersion) {
          console.log(`[提示] 源包已前进于装配态（CLI v${cliVersion} vs 装配 v${assembledVersion}），判分面可能过时——跑 atlas update 刷新；npx 缓存形态每次升级都会重新提示。`);
        }
      }
    } catch {
      // 握手失败不阻断 check
    }

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
      env: { ...process.env, ATLAS_PKG_ROOT: PKG_ROOT },
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'migrate': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const isFacts = passthroughArgs[0] === 'facts';
    const scriptName = isFacts ? 'atlas_facts_migrate.py' : 'atlas_migrate.py';
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', scriptName);
    const fallbackScript = path.join(PKG_ROOT, 'scripts', scriptName);
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const rest = isFacts ? passthroughArgs.slice(1) : passthroughArgs;

    const res = runPython([runScript, '--root', targetDir, ...rest], {
      stdio: 'inherit',
      env: { ...process.env, ATLAS_PKG_ROOT: PKG_ROOT },
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'workflow': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_workflow.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_workflow.py');
    const runScript = hasAutoChangeBundle(targetDir) ? scriptPath : fallbackScript;

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'incident': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_incident.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_incident.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'docs': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_docs.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_docs.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'topology': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_topology.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_topology.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'contracts': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_contracts.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_contracts.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'defer': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_defer.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_defer.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'receipt': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'verify_receipt.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'verify_receipt.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'classify': {
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_classify.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_classify.py');
    const res = runPython([fs.existsSync(scriptPath) ? scriptPath : fallbackScript, ...args.slice(1)], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'calibrate': {
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_calibrate.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_calibrate.py');
    const res = runPython([fs.existsSync(scriptPath) ? scriptPath : fallbackScript, ...args.slice(1)], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'metrics': {
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_metrics.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_metrics.py');
    const res = runPython([fs.existsSync(scriptPath) ? scriptPath : fallbackScript, ...args.slice(1)], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'change':
  case 'bug': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_change.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_change.py');
    const runScript = hasAutoChangeKernel(targetDir) ? scriptPath : fallbackScript;
    const kindArgs = command === 'bug' && !passthroughArgs.includes('--kind')
      ? ['--kind', '缺陷'] : [];

    const res = runPython([runScript, '--root', targetDir, ...kindArgs, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'solution': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_solution.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_solution.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;

    // 装配副本新鲜度握手（同 check 分支；issue #86 / RFC-20261214-02 R9）：副本是旧快照时
    // `task create --apply` 会报 `ModuleNotFoundError: No module named '_support'`（源包侧已修，
    // 但采纳仓里的副本要 `atlas update` 才更新），不提示的话用户只会看到一条看不懂的堆栈。
    try {
      const assembledPkgPath = path.join(targetDir, '.atlas', 'package.json');
      const cliPkgPath = path.join(PKG_ROOT, 'package.json');
      if (fs.existsSync(assembledPkgPath) && fs.existsSync(cliPkgPath)) {
        const assembledVersion = JSON.parse(fs.readFileSync(assembledPkgPath, 'utf8')).version;
        const cliVersion = JSON.parse(fs.readFileSync(cliPkgPath, 'utf8')).version;
        if (assembledVersion && cliVersion && assembledVersion !== cliVersion) {
          console.log(`[提示] 源包已前进于装配态（CLI v${cliVersion} vs 装配 v${assembledVersion}），多仓命令可能过时——跑 atlas update 刷新装配副本。`);
        }
      }
    } catch {
      // 握手失败不阻断命令
    }

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
      env: { ...process.env, ATLAS_PKG_ROOT: PKG_ROOT },
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'review': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_review.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_review.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'eval': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    // RFC-20261207-05：atlas_eval.py 不再随 .atlas/scripts/ 装配到业务仓，
    // CLI 统一直连 PKG_ROOT/scripts/atlas_eval.py，彻底消除历史旧副本遮蔽。
    const runScript = path.join(PKG_ROOT, 'scripts', 'atlas_eval.py');

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'e2e': {
    const passthroughArgs = args.slice(1);
    const sub = passthroughArgs[0] || '';
    if (sub !== 'login') {
      console.error(`
[Atlas] 用法: atlas e2e login [--root <dir>] [--timeout <秒>]

  login   一次性人工登录入口：打开完整 app_base_url，人登录后 probe 通过才写
          .atlas-auth/state.json（仅 app_login.mode=real 可用；无人值守环境不弹窗）。
`);
      process.exit(2);
    }
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_e2e_login.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_e2e_login.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;
    const res = runPython([runScript, ...passthroughArgs.slice(1)], { stdio: 'inherit' });
    exitWithResult(res, 'python');
    break;
  }

  case 'console': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'e2e_console.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'e2e_console.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;

    console.log(`正在启动 E2E 用例评审控制台... (目标目录: ${targetDir})`);
    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'trace': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    // Atlas 源仓自管理工具，不装配进采纳仓；CLI 直连 PKG_ROOT/scripts。
    const runScript = path.join(PKG_ROOT, 'scripts', 'atlas_trace.py');
    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case 'report': {
    const passthroughArgs = args.slice(1);
    const targetDir = process.cwd();
    const scriptPath = path.join(targetDir, '.atlas', 'scripts', 'atlas_report.py');
    const fallbackScript = path.join(PKG_ROOT, 'scripts', 'atlas_report.py');
    const runScript = fs.existsSync(scriptPath) ? scriptPath : fallbackScript;

    const res = runPython([runScript, '--root', targetDir, ...passthroughArgs], {
      stdio: 'inherit',
    });
    exitWithResult(res, 'python');
    break;
  }

  case '-v':
  case '--version':
  case 'version': {
    const pkg = require(path.join(PKG_ROOT, 'package.json'));
    console.log(`${pkg.name} v${pkg.version}`);
    break;
  }

  case '-h':
  case '--help':
  case 'help':
    printHelp();
    break;

  case 'apply': {
    const sub = args.slice(1).join(' ') || 'adopt';
    console.error(`
[Atlas] 提示: 'apply' 是由 AI Coding Agent（如 Claude Code / Cursor / OpenCode）在会话中执行的认知编排技能，非终端独立脚本。

使用方式:
  1. 在 Agent 会话中直接输入大白话，例如:
     - "帮我把这个项目接入 Atlas 工作流" (意图 = adopt 存量开户)
     - "跑一下三环全量构建，建立应然基线" (意图 = all 全量构建)
     注意「装配 ≠ 开户」：开户产物是资产根/facts/（旧仓 prd/）与 .atlas/spec/structure/ 的内容。
     若 Agent 因 .atlas/ 已存在而回你「已接入」，改用下面第 2 种（确定性入口）。
  2. 或在支持 Slash Command 的平台中唤起技能:
     /atlas-apply ${sub}
`);
    process.exit(2);
    break;
  }

  default:
    if (command) {
      console.error(`\n[Atlas] 错误: 未知命令 '${command}'。\n`);
      printHelp();
      process.exit(2);
    }
    printHelp();
    break;
}
