/** @file
  Tell Samsung's bootloader that a restart is an ordinary one.

  Entering recovery leaves a saved "boot recovery" mode. The bootloader drops it
  when it sees NORMALBOOT, which Samsung's kernel stores on every plain restart.

  SPDX-License-Identifier: BSD-2-Clause-Patent
**/

#include <Uefi.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiLib.h>
#include <Protocol/EFIPmicPon.h>
#include <Protocol/ResetNotification.h>

// Bits 7:1 of the PM8150 PON soft spare register (0x88F).
#define RESTART_REASON_NORMALBOOT  0x14
#define RESTART_REASON_VALUE       (RESTART_REASON_NORMALBOOT << 1)
#define RESTART_REASON_MASK        0xFE

STATIC EFI_QCOM_PMIC_PON_PROTOCOL  *mPon;

STATIC
VOID
EFIAPI
SetNormalBoot (
  IN EFI_RESET_TYPE  Type,
  IN EFI_STATUS      ResetStatus,
  IN UINTN           DataSize,
  IN VOID            *Data OPTIONAL
  )
{
  EFI_STATUS  Status;
  UINT8       Value = 0;

  // A caller that passes its own reason knows better than we do.
  if (DataSize != 0) {
    return;
  }

  Status = mPon->SetSpareReg (0, EFI_PM_PON_SOFT_SPARE, RESTART_REASON_VALUE, RESTART_REASON_MASK);
  if (!EFI_ERROR (Status)) {
    Status = mPon->GetSpareReg (0, EFI_PM_PON_SOFT_SPARE, &Value);
  }

  // Stay on screen long enough to photograph.
  Print (L"\r\nRestart reason: %r, register %02x (want %02x)\r\n", Status, Value, RESTART_REASON_VALUE);
  gBS->Stall (3000000);
}

EFI_STATUS
EFIAPI
RestartReasonEntry (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_RESET_NOTIFICATION_PROTOCOL  *Notify;
  EFI_STATUS                       Status;

  Status = gBS->LocateProtocol (&gQcomPmicPonProtocolGuid, NULL, (VOID **)&mPon);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  Status = gBS->LocateProtocol (&gEfiResetNotificationProtocolGuid, NULL, (VOID **)&Notify);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  return Notify->RegisterResetNotify (Notify, SetNormalBoot);
}
