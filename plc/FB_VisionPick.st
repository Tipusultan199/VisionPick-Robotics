(* Offline teaching reference. Simulated task period 20 ms. No hardware I/O. *)
FUNCTION_BLOCK FB_VisionPick
VAR_INPUT
    StartPulse, ResetPulse, PoseValid, PathValid : BOOL;
    Ack, Done, VerificationReady, PlacementOK : BOOL;
    JobID, AckID, DoneID, VerificationID : DINT;
END_VAR
VAR_OUTPUT
    Request, AwaitResult, Verify, Accepted : BOOL;
    CurrentID, LastCompleted, GoodCount : DINT;
    State, Fault : INT;
END_VAR
VAR
    Age : INT;
    Previous : INT;
END_VAR
Accepted := FALSE;
Previous := State;
IF Age < 3000 THEN Age := Age + 1; END_IF;
CASE State OF
    0:
        IF StartPulse AND NOT ResetPulse AND NOT Ack AND NOT Done AND NOT VerificationReady THEN
            IF NOT PoseValid OR NOT PathValid THEN Fault := 1;
            ELSIF JobID <= CurrentID THEN Fault := 2;
            ELSE CurrentID := JobID; State := 10;
            END_IF;
        END_IF;
    10:
        IF Ack AND (AckID = CurrentID) AND NOT Done THEN State := 20;
        ELSIF Age >= 50 THEN Fault := 3;
        END_IF;
    20:
        IF Done AND (DoneID = CurrentID) AND NOT VerificationReady THEN State := 30;
        ELSIF Age >= 1000 THEN Fault := 4;
        END_IF;
    30:
        IF VerificationReady AND (VerificationID = CurrentID) THEN
            IF PlacementOK AND (CurrentID > LastCompleted) THEN
                LastCompleted := CurrentID;
                GoodCount := GoodCount + 1;
                Accepted := TRUE;
                State := 40;
            ELSE Fault := 5;
            END_IF;
        ELSIF Age >= 100 THEN Fault := 6;
        END_IF;
    40:
        IF NOT Ack AND NOT Done AND NOT VerificationReady THEN State := 0;
        ELSIF Age >= 100 THEN Fault := 7;
        END_IF;
    90:
        IF ResetPulse AND NOT StartPulse AND NOT Ack AND NOT Done AND NOT VerificationReady THEN
            Fault := 0;
            State := 0;
        END_IF;
    ELSE Fault := 99;
END_CASE;
IF Fault <> 0 THEN State := 90; END_IF;
IF Previous <> State THEN Age := 0; END_IF;
Request := State = 10;
AwaitResult := State = 20;
Verify := State = 30;
END_FUNCTION_BLOCK
