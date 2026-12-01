@echo off
rem Sobe o Vantia CRM em http://localhost:8090 (banco local na pasta data\).
cd /d "%~dp0"
set "JAVA_HOME=C:\Program Files\JetBrains\IntelliJ IDEA 2026.1.1\jbr"
set "MVN=C:\Program Files\JetBrains\IntelliJ IDEA 2026.1.1\plugins\maven\lib\maven3\bin\mvn.cmd"
call "%MVN%" -q package -DskipTests || (echo Falhou a compilacao. & pause & exit /b 1)
start "" http://localhost:8090
"%JAVA_HOME%\bin\java" -jar target\vantia-crm.jar
pause
