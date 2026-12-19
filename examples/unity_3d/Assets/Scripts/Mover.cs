using UnityEngine;

// Top-down mover on a round arena: input sets a target velocity, FixedUpdate accelerates towards it.
public class Mover : MonoBehaviour
{
    public float speed = 3f;
    public float accel = 12f;
    public float arenaRadius = 6f;
    public Transform platform;
    public float touchDistance = 1.5f;

    public float distance;
    public int touches;
    public int boosts;
    Vector3 velocity;
    bool near;
    float boostLeft;

    void FixedUpdate()
    {
        Vector3 input = new Vector3(Input.GetAxisRaw("Horizontal"), 0f, Input.GetAxisRaw("Vertical"));
        float s = boostLeft > 0f ? speed * 2f : speed;
        velocity = Vector3.MoveTowards(velocity, input * s, accel * Time.deltaTime);
        Vector3 p = transform.position + velocity * Time.deltaTime;
        Vector3 flat = new Vector3(p.x, 0f, p.z);
        if (flat.magnitude > arenaRadius)
        {
            flat = Vector3.ClampMagnitude(flat, arenaRadius);
            velocity = Vector3.zero;
        }
        p = new Vector3(flat.x, p.y, flat.z);
        distance += Vector3.Distance(p, transform.position);
        transform.position = p;
        boostLeft = Mathf.Max(0f, boostLeft - Time.deltaTime);
    }

    void Update()
    {
        bool isNear = Vector3.Distance(transform.position, platform.position) < touchDistance;
        if (isNear && !near)
        {
            touches++;
            boostLeft = 1f;
            boosts++;
        }
        near = isNear;
    }
}
