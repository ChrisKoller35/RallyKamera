import sys
import tkinter as tk
from tkinter import messagebox, ttk
from dataclasses import dataclass
from typing import List, Optional, Tuple

import usb.core
import usb.util
from usb.backend import libusb1
import libusb_package


USB_CLASS_VIDEO = 0x0E
USB_SUBCLASS_VIDEOCONTROL = 0x01

CS_INTERFACE = 0x24
VC_INPUT_TERMINAL = 0x02
ITT_CAMERA = 0x0201

REQ_SET_CUR = 0x01
REQ_TYPE_CLASS_INTERFACE_OUT = 0x21

CT_SCANNING_MODE_CONTROL = 0x01
CT_AE_MODE_CONTROL = 0x02
CT_AE_PRIORITY_CONTROL = 0x03
CT_EXPOSURE_TIME_ABSOLUTE_CONTROL = 0x04
CT_EXPOSURE_TIME_RELATIVE_CONTROL = 0x05
CT_FOCUS_ABSOLUTE_CONTROL = 0x06
CT_FOCUS_RELATIVE_CONTROL = 0x07
CT_FOCUS_AUTO_CONTROL = 0x08
CT_IRIS_ABSOLUTE_CONTROL = 0x09
CT_IRIS_RELATIVE_CONTROL = 0x0A
CT_PANTILT_RELATIVE_CONTROL = 0x0B
CT_ROLL_ABSOLUTE_CONTROL = 0x0C
CT_ROLL_RELATIVE_CONTROL = 0x0D
CT_ZOOM_ABSOLUTE_CONTROL = 0x0E
CT_ZOOM_RELATIVE_CONTROL = 0x0F
CT_PANTILT_ABSOLUTE_CONTROL = 0x11
CT_PRIVACY_CONTROL = 0x13
CT_PANTILT_RESET_CONTROL = 0x14

PANTILT_RESET_BOTH = 0x03


@dataclass
class CameraDescriptor:
    vendor_id: int
    product_id: int
    bus: Optional[int]
    address: Optional[int]
    product_name: str

    @property
    def display_name(self) -> str:
        bus_addr = ""
        if self.bus is not None and self.address is not None:
            bus_addr = f" (Bus {self.bus}, Addr {self.address})"
        return f"{self.product_name} [{self.vendor_id:04x}:{self.product_id:04x}]{bus_addr}"


class UvcPtzController:
    def __init__(self) -> None:
        backend = libusb1.get_backend(find_library=lambda _: libusb_package.find_library())
        if backend is None:
            raise RuntimeError("libusb backend konnte nicht geladen werden.")
        self._backend = backend
        self._device: Optional[usb.core.Device] = None
        self._vc_interface_number: Optional[int] = None
        self._camera_terminal_id: Optional[int] = None

    def list_video_devices(self) -> List[CameraDescriptor]:
        devices = usb.core.find(find_all=True, backend=self._backend)
        result: List[CameraDescriptor] = []

        for dev in devices:
            try:
                if not self._has_video_control_interface(dev):
                    continue
                name = self._safe_product_name(dev)
                result.append(
                    CameraDescriptor(
                        vendor_id=dev.idVendor,
                        product_id=dev.idProduct,
                        bus=getattr(dev, "bus", None),
                        address=getattr(dev, "address", None),
                        product_name=name,
                    )
                )
            except usb.core.USBError:
                continue

        return result

    def connect(self, vendor_id: int, product_id: int) -> None:
        dev = usb.core.find(idVendor=vendor_id, idProduct=product_id, backend=self._backend)
        if dev is None:
            raise RuntimeError("Kamera nicht gefunden.")

        vc_intf = self._find_video_control_interface(dev)
        if vc_intf is None:
            raise RuntimeError("Keine UVC VideoControl-Schnittstelle gefunden.")

        camera_terminal_id = self._extract_camera_terminal_id(vc_intf.extra_descriptors)
        if camera_terminal_id is None:
            raise RuntimeError("Kamera-Terminal-ID konnte nicht ermittelt werden.")

        self._device = dev
        self._vc_interface_number = vc_intf.bInterfaceNumber
        self._camera_terminal_id = camera_terminal_id

    def stop_motion(self) -> None:
        self._ensure_connected()
        self._set_control(CT_PANTILT_RELATIVE_CONTROL, bytes([0x00, 0x00, 0x00, 0x00]))
        self._set_control(CT_ZOOM_RELATIVE_CONTROL, bytes([0x00, 0x00, 0x00]))

    def go_home(self) -> None:
        self._ensure_connected()
        self._set_control(CT_PANTILT_RESET_CONTROL, bytes([PANTILT_RESET_BOTH]))

    def _set_control(self, control_selector: int, payload: bytes) -> None:
        self._ensure_connected()
        assert self._device is not None
        assert self._vc_interface_number is not None
        assert self._camera_terminal_id is not None

        w_value = (control_selector << 8) | 0x00
        w_index = (self._vc_interface_number << 8) | self._camera_terminal_id

        transferred = self._device.ctrl_transfer(
            REQ_TYPE_CLASS_INTERFACE_OUT,
            REQ_SET_CUR,
            w_value,
            w_index,
            payload,
            timeout=1500,
        )
        if transferred != len(payload):
            raise RuntimeError(
                f"Unvollständige Übertragung: {transferred}/{len(payload)} Bytes für Control 0x{control_selector:02x}."
            )

    def _ensure_connected(self) -> None:
        if self._device is None or self._vc_interface_number is None or self._camera_terminal_id is None:
            raise RuntimeError("Keine Kamera verbunden. Bitte zuerst auswählen und verbinden.")

    def _has_video_control_interface(self, dev: usb.core.Device) -> bool:
        return self._find_video_control_interface(dev) is not None

    def _find_video_control_interface(self, dev: usb.core.Device):
        for cfg in dev:
            for intf in cfg:
                if (
                    intf.bInterfaceClass == USB_CLASS_VIDEO
                    and intf.bInterfaceSubClass == USB_SUBCLASS_VIDEOCONTROL
                ):
                    return intf
        return None

    def _extract_camera_terminal_id(self, extra_descriptors: bytes) -> Optional[int]:
        i = 0
        data = bytes(extra_descriptors or b"")

        while i + 2 <= len(data):
            length = data[i]
            if length == 0 or i + length > len(data):
                break

            descriptor = data[i : i + length]
            descriptor_type = descriptor[1]
            descriptor_subtype = descriptor[2] if len(descriptor) > 2 else None

            if (
                descriptor_type == CS_INTERFACE
                and descriptor_subtype == VC_INPUT_TERMINAL
                and len(descriptor) >= 8
            ):
                terminal_type = descriptor[4] | (descriptor[5] << 8)
                if terminal_type == ITT_CAMERA:
                    return descriptor[3]

            i += length

        return None

    def _safe_product_name(self, dev: usb.core.Device) -> str:
        try:
            if dev.iProduct:
                name = usb.util.get_string(dev, dev.iProduct)
                if name:
                    return name
        except usb.core.USBError:
            pass
        return "UVC Kamera"


class RallyControllerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Rally PTZ Controller")
        self.root.geometry("560x260")
        self.root.resizable(False, False)

        self.controller = UvcPtzController()
        self.devices: List[CameraDescriptor] = []

        self._build_ui()
        self._refresh_devices()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Kamera auswählen:").grid(row=0, column=0, sticky="w")

        self.device_var = tk.StringVar()
        self.device_combo = ttk.Combobox(frame, textvariable=self.device_var, state="readonly", width=60)
        self.device_combo.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 10))

        self.refresh_btn = ttk.Button(frame, text="Aktualisieren", command=self._refresh_devices)
        self.refresh_btn.grid(row=2, column=0, sticky="w")

        self.connect_btn = ttk.Button(frame, text="Verbinden", command=self._connect_selected)
        self.connect_btn.grid(row=2, column=1, sticky="w", padx=(8, 0))

        self.stop_btn = ttk.Button(frame, text="STOPP", command=self._stop_motion)
        self.stop_btn.grid(row=3, column=0, sticky="ew", pady=(16, 0))

        self.home_btn = ttk.Button(frame, text="Home", command=self._go_home)
        self.home_btn.grid(row=3, column=1, sticky="ew", pady=(16, 0), padx=(8, 0))

        self.status_var = tk.StringVar(value="Bereit")
        status = ttk.Label(frame, textvariable=self.status_var, foreground="#1f4e79")
        status.grid(row=4, column=0, columnspan=3, sticky="w", pady=(20, 0))

        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(2, weight=1)

    def _refresh_devices(self) -> None:
        try:
            self.devices = self.controller.list_video_devices()
        except Exception as exc:
            self._set_status(f"Fehler beim Suchen: {exc}", is_error=True)
            return

        values = [d.display_name for d in self.devices]
        self.device_combo["values"] = values

        if values:
            self.device_combo.current(0)
            self._set_status(f"{len(values)} Kamera(s) gefunden.")
        else:
            self._set_status("Keine UVC-Kamera gefunden.", is_error=True)

    def _connect_selected(self) -> None:
        index = self.device_combo.current()
        if index < 0 or index >= len(self.devices):
            self._set_status("Bitte zuerst eine Kamera auswählen.", is_error=True)
            return

        selected = self.devices[index]

        try:
            self.controller.connect(selected.vendor_id, selected.product_id)
            self._set_status(f"Verbunden: {selected.display_name}")
        except Exception as exc:
            self._set_status(f"Verbindung fehlgeschlagen: {exc}", is_error=True)

    def _stop_motion(self) -> None:
        try:
            self.controller.stop_motion()
            self._set_status("STOPP gesendet: Pan/Tilt/Zoom angehalten.")
        except Exception as exc:
            self._set_status(f"STOPP fehlgeschlagen: {exc}", is_error=True)

    def _go_home(self) -> None:
        try:
            self.controller.go_home()
            self._set_status("Home gesendet: Kamera fährt zur Ausgangsposition.")
        except Exception as exc:
            self._set_status(f"Home fehlgeschlagen: {exc}", is_error=True)

    def _set_status(self, message: str, is_error: bool = False) -> None:
        self.status_var.set(message)
        if is_error:
            print(message, file=sys.stderr)


def main() -> None:
    root = tk.Tk()
    app = RallyControllerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
