# Lists the BricoNeo serial ports and their role.
# Run: powershell -ExecutionPolicy Bypass -File LSPORTS.PS1
$r = @{'BricoNeo Console' = 'Console  commands, terminal'; 'BricoNeo Data' = 'Data     ROM upload (sendrom.py)'}
# -PresentOnly: skips the ports of past plugs
$a = Get-PnpDevice -Class Ports -PresentOnly
$f = $a | ? InstanceId -like 'USB\VID_CAFE&PID_4002&MI*' | % {
  [pscustomobject]@{
    # FriendlyName is translated
    Port = (gp "HKLM:\SYSTEM\CurrentControlSet\Enum\$($_.InstanceId)\Device Parameters").PortName
    # usbser hides interface names
    Role = ($r[($_ | Get-PnpDeviceProperty DEVPKEY_Device_BusReportedDeviceDesc).Data], '?' -ne $null)[0]
    Serial = (($_ | Get-PnpDeviceProperty DEVPKEY_Device_Parent).Data -split '\\')[-1]
  }
} | sort Serial, Role
if (!$f) { [Console]::Error.WriteLine("No BricoNeo found (seen: $($a.FriendlyName -join ', '))"); exit 1 }
$w = ($f.Port | % Length | measure -Max).Maximum
$f | % { '{0}  {1,-32}  BricoNeo {2}' -f $_.Port.PadRight($w), $_.Role, $_.Serial }
