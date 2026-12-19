using UnityEngine;

// Side-view player: run with the Horizontal axis, jump with the Jump button, land on a flat ground line.
public class PlayerController : MonoBehaviour
{
    public float speed = 4f;
    public float jumpSpeed = 9f;
    public float gravity = -25f;
    [SerializeField] private float groundY = -2f;
    [SerializeField] private float halfWidth = 7.5f;
    public int score;
    public int jumps;
    public int pickups;

    Vector2 velocity;
    bool grounded;

    void Awake()
    {
        velocity = Vector2.zero;
    }

    void Start()
    {
        grounded = transform.position.y <= groundY;
    }

    void Update()
    {
        float h = Input.GetAxisRaw("Horizontal");
        velocity.x = h * speed;
        if (grounded && Input.GetButtonDown("Jump"))
        {
            velocity.y = jumpSpeed;
            grounded = false;
            jumps++;
        }
        velocity.y += gravity * Time.deltaTime;
        Vector3 p = transform.position + new Vector3(velocity.x, velocity.y, 0f) * Time.deltaTime;
        if (p.y <= groundY)
        {
            p.y = groundY;
            velocity.y = 0f;
            grounded = true;
        }
        p.x = Mathf.Clamp(p.x, -halfWidth, halfWidth);
        transform.position = p;
    }

    public void AddScore(int points)
    {
        score += points;
        pickups++;
    }
}
