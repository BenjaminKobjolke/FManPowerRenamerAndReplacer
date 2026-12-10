@echo off
REM Runs the unit tests of the pure naming logic. Exits with the test runner's own code.
REM There are no integration tests: everything else needs a running fman.
pushd "%~dp0.."
echo Running unit tests (test_naming.py)...
python -u test_naming.py -v
set TESTRESULT=%ERRORLEVEL%
popd
exit /b %TESTRESULT%
