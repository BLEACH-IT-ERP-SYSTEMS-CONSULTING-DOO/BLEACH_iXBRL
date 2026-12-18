Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"

!ifndef APP_VERSION
!error "Run packaging\build_all.bat to supply APP_VERSION"
!endif
!define PRODUCT "BLEACH iXBRL"
!define COMPANY "BLEACH IT ERP SYSTEMS CONSULTING"
!define EXE "BLEACHiXBRL.exe"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\BLEACHiXBRL"

Name "${PRODUCT} ${APP_VERSION}"
OutFile "..\installer\BLEACHiXBRL-${APP_VERSION}-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\BLEACHiXBRL"
InstallDirRegKey HKCU "${KEY}" "InstallLocation"
RequestExecutionLevel user
BrandingText "Dimitrije Vasov · ${COMPANY}"
SetCompressor /SOLID lzma
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "${PRODUCT}"
VIAddVersionKey "FileDescription" "${PRODUCT} Setup"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "CompanyName" "${COMPANY}"
VIAddVersionKey "LegalCopyright" "© 2026 ${COMPANY}"
VIAddVersionKey "Comments" "Dimitrije Vasov"
!define MUI_ICON "bleach_ixbrl.ico"
!define MUI_UNICON "bleach_ixbrl.ico"
!define MUI_COMPONENTSPAGE_NODESC
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE.txt"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SerbianLatin"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Potreban je 64-bitni Windows." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section "BLEACH iXBRL + Arelle" Main
  SectionIn RO
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File "..\dist\windows\${EXE}"
  DetailPrint "Provera konverzije i Arelle validacije..."
  ClearErrors
  ExecWait '"$PLUGINSDIR\${EXE}" --self-test' $0
  ${If} ${Errors}
  ${OrIf} $0 != 0
    MessageBox MB_ICONSTOP "Provera Arelle nije uspela. Pogledajte $LOCALAPPDATA\BLEACHiXBRL\app.log" /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
  SetOutPath "$INSTDIR"
  ClearErrors
  CopyFiles /SILENT "$PLUGINSDIR\${EXE}" "$INSTDIR\${EXE}"
  ${If} ${Errors}
    MessageBox MB_ICONSTOP "Zatvorite prethodnu verziju aplikacije i ponovite instalaciju." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
  File "..\LICENSE.txt"
  File "..\README.md"
  File "..\build\windows\THIRD_PARTY.txt"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${PRODUCT}"
  WriteRegStr HKCU "${KEY}" "Publisher" "${COMPANY}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  CreateShortcut "$SMPROGRAMS\${PRODUCT}.lnk" "$INSTDIR\${EXE}"
SectionEnd

Section /o "Prečica na radnoj površini"
  CreateShortcut "$DESKTOP\${PRODUCT}.lnk" "$INSTDIR\${EXE}"
  WriteRegDWORD HKCU "${KEY}" "DesktopShortcut" 1
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\${EXE}"
  IfFileExists "$INSTDIR\${EXE}" 0 +3
    SetErrorLevel 1
    Abort
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\THIRD_PARTY.txt"
  Delete "$SMPROGRAMS\${PRODUCT}.lnk"
  ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
  ${If} $0 == 1
    Delete "$DESKTOP\${PRODUCT}.lnk"
  ${EndIf}
  DeleteRegKey HKCU "${KEY}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
