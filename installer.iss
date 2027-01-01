#define AppVer GetEnv("APP_VER")
[Setup]
AppId=MOT Studio Render
AppName=MOT Studio Render
AppVersion={#AppVer}
AppVerName=MOT Studio Render {#AppVer}
VersionInfoVersion={#AppVer}.0
VersionInfoProductVersion={#AppVer}.0
UninstallDisplayName=MOT Studio Render {#AppVer}
AppPublisher=MOT Studio
VersionInfoCompany=MOT Studio
DefaultDirName={autopf}\MOT Studio Render
DefaultGroupName=MOT Studio Render
OutputBaseFilename=MOT_Studio_Render_Setup_{#AppVer}
OutputDir=installer_out
SetupIconFile=mot_logo.ico
WizardStyle=modern dark
DisableWelcomePage=no
WizardImageStretch=yes
WizardImageFile=wiz_big.bmp
WizardSmallImageFile=wiz_small.bmp
WizardImageBackColor=$111310
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
PrivilegesRequired=lowest
[Messages]
WelcomeLabel1=MOT Studio Render
WelcomeLabel2=Create images, direct shots and finish video in one workspace.%n%nSave your work and close MOT Studio before you continue.
ButtonNext=&Continue
ButtonBack=&Back
WizardSelectDir=Installation folder
SelectDirDesc=Choose where to install MOT Studio Render.
SelectDirBrowseLabel=Select Browse to use a different folder.
WizardSelectProgramGroup=Start menu shortcuts
WizardReady=Ready to install
ReadyLabel1=Review your installation settings.
WizardInstalling=Installing MOT Studio Render
InstallingLabel=Setting up your creative tools. This may take a few minutes.
FinishedHeadingLabel=Your studio is ready
FinishedLabel=MOT Studio Render {#AppVer} is installed. Choose Finish to close setup.
FinishedLabelNoIcons=MOT Studio Render {#AppVer} is installed. Choose Finish to close setup.

[InstallDelete]
; MOT Flora is a program of its own now: its page and the web engine it needed are cleared from an earlier installation
Type: files; Name: "{app}\_internal\MOT-Flora.html"
Type: files; Name: "{app}\_internal\PySide6\QtWebEngine*"
Type: files; Name: "{app}\_internal\PySide6\Qt6WebEngine*.dll"
Type: files; Name: "{app}\_internal\PySide6\resources\qtwebengine*"
Type: filesandordirs; Name: "{app}\_internal\PySide6\translations\qtwebengine_locales"
[Files]
Source: "mot_logo.ico"; DestDir: "{app}"; DestName: "mot-lime-v2.ico"; Flags: ignoreversion
Source: "dist\MOT_Studio_Render\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "engine\core\*"; DestDir: "{app}\engine\core"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{group}\MOT Studio Render"; Filename: "{app}\MOT_Studio_Render.exe"; IconFilename: "{app}\mot-lime-v2.ico"; AppUserModelID: "MOT.Studio.Render"
Name: "{autodesktop}\MOT Studio Render"; Filename: "{app}\MOT_Studio_Render.exe"; IconFilename: "{app}\mot-lime-v2.ico"; AppUserModelID: "MOT.Studio.Render"
[Run]
Filename: "{app}\MOT_Studio_Render.exe"; Parameters: "--after-update"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\MOT_Studio_Render.exe"; Parameters: "--after-update"; Flags: nowait runasoriginaluser; Check: WizardSilent
[Code]
const
  Lime = $78FAD6;
  Muted = $B9BDB6;

procedure InitializeWizard;
var
  Version: TNewStaticText;
begin
  WizardForm.Caption := 'MOT Studio Render   /   Setup';
  Version := TNewStaticText.Create(WizardForm);
  Version.Parent := WizardForm;
  Version.Font.Name := 'Segoe UI';
  Version.Font.Style := [fsBold];
  Version.Font.Color := Muted;
  Version.Caption := 'MOT   /   {#AppVer}';
  Version.Left := ScaleX(18);
  Version.Top := WizardForm.NextButton.Top + (WizardForm.NextButton.Height - Version.Height) div 2;
  WizardForm.WelcomeLabel1.Font.Color := Lime;
  WizardForm.FinishedHeadingLabel.Font.Color := Lime;
  WizardForm.PageNameLabel.Font.Color := Lime;
  WizardForm.WelcomeLabel2.Font.Color := Muted;
  WizardForm.FinishedLabel.Font.Color := Muted;
end;
