class ScenGenTowns extends GSInfo {
  function GetAuthor()      { return "ottd-scengen"; }
  function GetName()        { return "ScenGenTowns"; }
  function GetDescription() { return "Founds towns at exact positions for ottd-scengen"; }
  function GetVersion()     { return 1; }
  function GetDate()        { return "2026-12-14"; }
  function CreateInstance() { return "ScenGenTowns"; }
  function GetShortName()   { return "SGTW"; }
  function GetAPIVersion()  { return "14"; }
}
RegisterGS(ScenGenTowns());
