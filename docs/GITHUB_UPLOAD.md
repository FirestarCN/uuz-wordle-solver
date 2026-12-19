# 上传 GitHub 与发布 EXE

建议仓库名为 `wordle-solver`，项目显示名称为 **Wordle求解器**。

## 方法一：使用网页上传

不需要安装 Git。

### 1. 创建仓库

1. 登录 GitHub，点击右上角 **+ → New repository**。
2. `Repository name` 填 `wordle-solver`。
3. `Description` 可填写：`离线 Windows Wordle求解器：识别 5–10 字母棋盘截图，按规则和常用程度推导候选词。`
4. 想让其他人下载使用，选择 **Public**；只想自己保存，选择 **Private**。
5. README、`.gitignore` 和许可证已准备好，创建页面不用再生成这些文件。
6. 点击 **Create repository**。

### 2. 上传源码

1. 解压 `Wordle求解器-GitHub.zip`，进入其中的 `wordle-solver` 文件夹。
2. 在新仓库页面点击 **uploading an existing file**；已有仓库则选择 **Add file → Upload files**。
3. 将 `wordle-solver` 文件夹**里面的文件和子文件夹**拖进上传区，保持相对目录结构。
4. 确认 README.md 在仓库根目录，并且包含 `data`、`tests`、`docs`、`.github` 等文件夹。
5. 留意 `.gitignore`、`.gitattributes` 和 `.github` 也要上传。
6. 在提交说明中填写 `Initial release of Wordle求解器`，点击 **Commit changes**。

不要把 ZIP 文件本身当作源码上传，也不要将 EXE 上传到源码文件列表。

### 3. 发布 EXE

1. 在仓库首页右侧点击 **Releases**，再点击 **Create a new release** 或 **Draft a new release**。
2. 在 **Choose a tag** 中输入 `v1.0.0`，选择创建这个新标签，目标分支选 `main`。
3. 标题填写 `Wordle求解器 v1.0.0`。
4. 将本项目 `docs/RELEASE_NOTES.md` 的正文复制到发布说明中。
5. 将 `Wordle求解器.exe` 和 `使用说明.txt` 拖到发布附件区。建议同时附上 `THIRD_PARTY_NOTICES.txt`。
6. 点击 **Publish release**。

发布后，别人可以从仓库的 Releases 下载 EXE，README 中的下载提示也就可以使用。

**为什么 EXE 放 Releases？** 当前 EXE 约 78 MB，超过 GitHub 网页源码上传的每文件 25 MiB 限制。源码中的单个文件都小于这个限制。EXE 作为 Release 附件发布更合适，也便于后续发布新版本。

## 方法二：使用 Git 上传

如果已安装 Git，在解压后的 `wordle-solver` 文件夹打开 PowerShell，执行：

```powershell
git init -b main
git add .
git commit -m "Initial release of Wordle求解器"
git remote add origin https://github.com/你的用户名/wordle-solver.git
git push -u origin main
```

先在 GitHub 创建同名空仓库，再执行这些命令。把远程地址中的 `你的用户名` 换成真实 GitHub 用户名。

如果 Git 提示还未设置作者信息，可以只对本仓库设置：

```powershell
git config user.name "你的 GitHub 用户名"
git config user.email "GitHub 设置中显示的提交邮箱"
git commit -m "Initial release of Wordle求解器"
git push -u origin main
```

邮箱可使用 GitHub **Settings → Emails** 中提供的隐私提交邮箱。登录提示按照 Git 或凭据管理器的提示完成；不要将账号令牌写入项目文件。

源码推送后，按照“发布 EXE”的步骤创建 Release。

## 自动打包

项目内置 `.github/workflows/build.yml`。

- 推送到 `main` 时，会执行测试并构建 Windows EXE。
- 也可进入 **Actions → Build Windows EXE → Run workflow** 手动启动。
- 工作流成功后，打开那次运行，在 **Artifacts** 下载 `WordleSolver-Windows-x64` 并解压得到 EXE。
- 工作流只生成构建附件，不自动发布 Release。确认文件后再手动上传发布。
- 如果仓库禁用了 Actions，需要先在仓库设置中允许工作流运行；第一次运行时也可能需要在 Actions 页面启用它。

## 后续更新

修改源码并提交后，可以用 Actions 重新打包。发布新版本时使用新标签，例如 `v1.0.1`，并更新 `CHANGELOG.md` 和发布说明。

## 官方说明

```text
上传文件：https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository
创建 Release：https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository
```
