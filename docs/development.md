# Development

Run the tests from the repository root. They use a temporary data folder and no phone:

```bash
python3 -m unittest discover -s tests -t .
```

The read-only phone test is skipped unless you ask for it:

```bash
DUST_DEVICE_TESTS=1 python3 -m unittest tests.integration.test_device
```

Never add a test that erases a phone to the normal run.

**Set Restrictions** (`modules/setup.py`) erases the phone. Nothing is erased before the user types `ERASE`.

To add a feature: option in `menus/`, conversation in `modules/`, the work in `services/`,
phone calls in `tools/device.py`.
