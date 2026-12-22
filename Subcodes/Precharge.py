import lgpio

FET_CTL = 0
PRECHARGE = 12
CHIP = 4

h = None

#####*****CHANGES*****#####
# ---------------------------------------------------------------------------
# Power-up sequence (PRECHARGE is GPIO12, active LOW)
# ---------------------------------------------------------------------------
# START_PRECHARGE, wait for the bus to rise through the precharge resistor,
# OPEN_FET (closes the MOSFETs), TURN_OFF_PRECHARGE, then confirm the bus with
# classify_bus_voltage() and open the FETs again if it is not up.

BUS_MIN_VOLTAGE = 22.0  # the bus must reach this once the FETs are closed
BUS_SETTLE_S = 0.2      # let the bus come up before believing a reading
BUS_DEAD_MAX_V = 2.0    # with the FETs off the monitor should read ~nothing


def classify_bus_voltage(volts):
    """
    Decide whether the bus came up properly, from a reading taken AFTER the
    FETs were closed.

    The battery monitor sits on the OUTPUT of the MOSFETs, so it reads roughly
    nothing until they conduct - there is nothing to check beforehand. The
    sequence is therefore close the FETs, let the bus settle, then confirm it
    is actually up; if it is not, open them again.

    Pure function - takes the reading, does no I2C of its own. Each caller
    reads the INA228 with whatever locking it already uses and passes the
    number in, so there is one definition of "up" and no bus contention.

    Returns (ok, message), with the message written to be shown to the operator
    as-is: what was measured and what was needed.
    """
    if volts is None:
        return False, "no reading from the battery monitor - check the I2C wiring"

    if volts < BUS_MIN_VOLTAGE:
        return False, (f"bus only reached {volts:.2f} V with the FETs on, "
                       f"needs at least {BUS_MIN_VOLTAGE:.0f} V. "
                       f"Check the battery, the fuse and the FET wiring")

    return True, f"{volts:.2f} V OK"
#####*****END CHANGES*****#####


def INITIALIZE_SYSTEM():
    global h

    try:
        if h is None:
            h = lgpio.gpiochip_open(CHIP)

        try:
            #####*****CHANGES*****#####
            # level=1 (precharge OFF) added. Without it the claim defaults to
            # level 0, which on this active-LOW line energises the precharge
            # path for the few lines until the gpio_write below turns it off.
            # Harmless when precharge worked; not something we want to pulse at
            # all now that the circuit is faulty.
            lgpio.gpio_claim_output(h, PRECHARGE, level=1)
            #####*****END CHANGES*****#####
        except:
            pass

        try:
            lgpio.gpio_claim_output(h, FET_CTL)
        except:
            pass

        lgpio.gpio_write(h, FET_CTL, 0)
        lgpio.gpio_write(h, PRECHARGE, 1)

        print("System initialized and precharge off, FET off")

    except Exception as e:
        print(f"PRECHARGE INIT ERROR: {e}")
        raise


def START_PRECHARGE():
    """
    Energise the precharge path (PRECHARGE is active LOW).

    The caller must then wait for the bus voltage to rise before closing the
    FETs - see Hobbywing_Prop_Test.power_up().
    """
    global h

    try:
        if h is None:
            raise RuntimeError("GPIO chip not initialized")

        lgpio.gpio_write(h, PRECHARGE, 0)
        print("Precharge on")

    except Exception as e:
        print(f"PRECHARGE START ERROR: {e}")
        raise


def OPEN_FET():
    global h

    try:
        if h is None:
            raise RuntimeError("GPIO chip not initialized")

        lgpio.gpio_write(h, FET_CTL, 1)
        print("FET ON")

    except Exception as e:
        print(f"FET OPEN ERROR: {e}")
        raise


def TURN_OFF_PRECHARGE():
    #####*****CHANGES*****#####
    # Still called, still correct: it drives PRECHARGE to its inactive level,
    # which is now where the line lives permanently. Redundant while precharge
    # is disabled, but harmless, and it keeps the sequence intact for the
    # redesign. Nothing to comment out here.
    #####*****END CHANGES*****#####
    global h

    try:
        if h is None:
            raise RuntimeError("GPIO chip not initialized")

        lgpio.gpio_write(h, PRECHARGE, 1)
        print("Precharge off")

    except Exception as e:
        print(f"PRECHARGE OFF ERROR: {e}")
        raise


def CLOSE_FET():
    global h

    if h is None:
        return

    try:
        lgpio.gpio_write(h, FET_CTL, 0)
        print("FET OFF")

    except Exception as e:
        print(f"FET CLOSE ERROR: {e}")

def CLOSE_SYSTEM():
    global h

    if h is None:
        return

    try:
        lgpio.gpio_write(h, PRECHARGE, 1)
        lgpio.gpio_write(h, FET_CTL, 0)

        lgpio.gpiochip_close(h)

        print("GPIO CLOSED and Precharge off, FET off")

    except Exception as e:
        print(f"GPIO CLOSE ERROR: {e}")

    finally:
        h = None