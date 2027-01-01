"""Project Chrono 10.0 Sedan. Flat, dry road. No graphics or sensor stack."""

import pychrono as ch
import pychrono.vehicle as veh

SUBSTEP = 0.002
TICKS = 50


class Sedan:
    def __init__(self, x, y, yaw, cars, parts):
        self.model = model = veh.Sedan()
        model.SetContactMethod(ch.ChContactMethod_SMC)
        model.SetChassisCollisionType(veh.CollisionType_HULLS)
        model.SetTireType(veh.TireModelType_TMEASY)
        model.EnableBrakeLocking(True)
        model.SetInitPosition(
            ch.ChCoordsysd(ch.ChVector3d(x, y, 0.25), ch.QuatFromAngleZ(yaw))
        )
        model.Initialize()
        self.car = model.GetVehicle()
        self.system = model.GetSystem()
        body = self.car.GetChassisBody()
        if not body.IsCollisionEnabled() or not body.GetCollisionModel().GetNumShapes():
            raise RuntimeError("Missing Sedan collision hull")
        self.surface = veh.FlatTerrain(0.0, 0.9)
        self.transmission = veh.CastToChAutomaticTransmission(
            self.car.GetTransmission()
        )
        self.inputs = veh.DriverInputs()
        self.gear = 1
        material = ch.ChContactMaterialSMC()
        for u, w, a, b in parts[1:]:
            shape = ch.ChCollisionShapeBox(material, 2 * a, 2 * b, 0.15)
            body.AddCollisionShape(
                shape, ch.ChFramed(ch.ChVector3d(u, w, 0.88), ch.QUNIT)
            )
        for index, (left, low, right, high) in enumerate(cars):
            mirror = index % len(parts) != 0
            box = ch.ChBodyEasyBox(
                right - left,
                high - low,
                0.15 if mirror else 1.5,
                1000.0,
                False,
                True,
                material,
            )
            box.SetFixed(True)
            box.SetPos(
                ch.ChVector3d(
                    (left + right) / 2, (low + high) / 2, 1.09 if mirror else 0.85
                )
            )
            self.system.AddBody(box)
        self.command(0.0, 0.0, 1.0, 1)
        for _ in range(300):
            if self.tick():
                raise ValueError("Contact while settling")

    def command(self, steering, throttle, brake, gear):
        if gear != self.gear:
            tr = self.transmission
            tr.SetDriveMode(tr.DriveMode_FORWARD if gear == 1 else tr.DriveMode_REVERSE)
            self.gear = gear
        self.inputs.m_steering = steering
        # Idle drive through the existing engine map. Fade with speed and brake
        # pressure. Never assign vehicle velocity or override a stronger pedal.
        speed = max(0.0, gear * self.car.GetSpeed())
        idle = 0.14 * max(0.0, 1 - speed / 1.25) * max(0.0, 1 - brake / 0.15)
        self.inputs.m_throttle = max(throttle, idle)
        self.inputs.m_braking = brake

    def tick(self):
        self.model.Synchronize(self.system.GetChTime(), self.inputs, self.surface)
        self.model.Advance(SUBSTEP)
        return self.system.GetNumContacts() > 0

    def pose(self):
        p = self.car.GetPos()
        return p.x, p.y, self.car.GetRot().GetCardanAnglesZYX().z

    def velocity(self):
        v = self.car.GetChassisBody().GetPosDt()
        return v.x, v.y

    def state(self):
        angle = (
            sum(self.car.GetSteeringAngle(0, side) for side in (veh.LEFT, veh.RIGHT))
            / 2
        )
        return (*self.pose(), self.car.GetSpeed(), angle)
