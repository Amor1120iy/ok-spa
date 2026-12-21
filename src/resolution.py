"""Validate the captured client area without forcing a single coordinate system."""

from ok import Logger

logger = Logger.get_logger(__name__)


def supports_resolution(width, height, modes):
    for ratio, (min_width, min_height) in modes.items():
        if width < min_width or height < min_height:
            continue
        x, y = map(int, ratio.split(':'))
        # Match ok-script's 1% ratio tolerance, including rounded sizes like 1366x768.
        if abs(width * y - height * x) * 100 <= height * x:
            return True
    return False


def install_resolution_check(controller):
    """Replace the single-ratio check on this app's StartController only."""
    modes = controller.config['resolution_modes']
    requirements = ' / '.join(f'{ratio} ≥ {w}x{h}' for ratio, (w, h) in modes.items())

    def check_resolution(frame=None):
        # check_device_error passes its existing frame; never wait for a second WGC frame.
        if frame is None:
            capture_frame = getattr(controller, 'try_capture_a_frame', None)
            if not callable(capture_frame):
                logger.error('StartController.try_capture_a_frame is missing; resolution check skipped')
                return None
            frame = capture_frame()
        if frame is None:
            return controller.tr('Capture failed, please check game window')
        height, width = frame.shape[:2]
        if supports_resolution(width, height, modes):
            return None
        message = controller.tr(
            'Resolution {resolution} check failed, some tasks might not work correctly!'
        ).format(resolution=f'{width}x{height}')
        return f'{message}\n{requirements}'

    controller.check_resolution = check_resolution
