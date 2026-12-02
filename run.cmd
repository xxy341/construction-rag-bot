@echo off
rem 统一脚本入口：自动切到项目目录并激活虚拟环境，免去每次 cd + activate。
rem 用法：  run.cmd <任务>
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo [!] 未找到 .venv 虚拟环境
    echo     请先执行:  python -m venv .venv
    exit /b 1
)
call .venv\Scripts\activate.bat

set "TASK=%~1"
if "%TASK%"=="" set "TASK=help"
shift

if /i "%TASK%"=="help"     goto help
if /i "%TASK%"=="ingest"   goto ingest
if /i "%TASK%"=="eval"     goto eval
if /i "%TASK%"=="ab"       goto ab
if /i "%TASK%"=="test"     goto test
if /i "%TASK%"=="demo"     goto demo
if /i "%TASK%"=="serve"    goto serve
if /i "%TASK%"=="vector"   goto vector

echo [x] 未知任务: %TASK%
goto help

:help
echo.
echo   run.cmd ingest   重建向量库（切片 -^> 向量化 -^> 写入 build/vectors.npy）
echo   run.cmd eval     跑评测集，输出 召回命中率 / 拒答正确率 / 误拒率
echo   run.cmd ab       A/B 对照：混合检索 + 纯向量，两份报告分别落盘
echo   run.cmd vector   只跑纯向量对照组（USE_BM25=0）
echo   run.cmd test     跑单元测试（pytest）
echo   run.cmd demo     端到端演示，可带问题:  run.cmd demo "问题1" "问题2"
echo   run.cmd serve    启动 FastAPI 服务，浏览器打开 http://127.0.0.1:8000/docs
echo.
exit /b 0

:ingest
python ingest.py
goto end

:eval
python eval\run_eval.py
goto end

:ab
echo === 组 A：混合检索（向量 + BM25）===
python eval\run_eval.py
copy /y eval\report.json eval\report_hybrid.json >nul
echo.
echo === 组 B：纯向量对照（USE_BM25=0）===
set USE_BM25=0
python eval\run_eval.py
copy /y eval\report.json eval\report_vector_only.json >nul
set USE_BM25=
echo.
echo 两份报告已保存：eval\report_hybrid.json  /  eval\report_vector_only.json
goto end

:vector
set USE_BM25=0
python eval\run_eval.py
copy /y eval\report.json eval\report_vector_only.json >nul
set USE_BM25=
goto end

:test
python -m pytest -q
goto end

:demo
python demo.py %1 %2 %3 %4 %5 %6 %7 %8
goto end

:serve
python -m uvicorn app:app --host 127.0.0.1 --port 8000
goto end

:end
endlocal
