using UnityEngine;

// Moves its object around its start position: sine on `amplitude`, plus a ping-pong lift.
public class Oscillator : MonoBehaviour
{
    public Vector3 amplitude = new Vector3(2f, 0f, 0f);
    public float period = 3f;
    public float lift = 0.5f;

    Vector3 origin;
    float t;

    void Start()
    {
        origin = transform.localPosition;
    }

    void Update()
    {
        t += Time.deltaTime;
        float phase = Mathf.Sin(t * 2f * Mathf.PI / period);
        transform.localPosition = origin + amplitude * phase + Vector3.up * Mathf.PingPong(t, lift);
    }
}
